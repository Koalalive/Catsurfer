import argparse
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import nibabel as nib
import numpy as np
import trimesh

from tests import ROOT

# isort: split
from export_printable import join_cortex
from mesh_core import (
    Grid,
    Mask,
    as_mesh,
    checked_stl,
    display_pair,
    export_set,
    labels,
    load_mask,
    load_surface,
    mesh_from_volume,
    nonnegative,
    on_bed,
    positive,
    safe_name,
    separate,
    stats,
    surface_density,
)
from verify_exports import verify


class MeshTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.path = self.root / "mask.nii.gz"

    def save(self, values, affine=None):
        image = nib.Nifti1Image(values, np.eye(4) if affine is None else affine)
        nib.save(image, self.path)

    def test_invalid_cli_numbers_and_paths(self):
        for fn, values in [(positive, ("nan", "inf", "-1", "0")),
                           (nonnegative, ("NaN", "-inf", "-0.1")),
                           (safe_name, ("../study", ".", "a/b", "-v", "a;exit")),
                           (labels, ("0", "-1,2"))]:
            for value in values:
                with self.subTest(fn=fn.__name__, value=value), self.assertRaises(argparse.ArgumentTypeError):
                    fn(value)
        self.assertEqual(labels("5,2,2"), (2, 5))
        self.assertEqual(nonnegative("0"), 0)

    def test_mask_rejects_empty_4d_nonfinite_and_non_integer_labels(self):
        for image, selected in [(np.zeros((5, 6, 7)), None), (np.ones((5, 6, 7, 2)), None),
                                (np.ones((5, 6, 7)) * np.nan, None),
                                (np.ones((5, 6, 7)) * 1.5, (1,)),
                                (np.ones((5, 6, 7)), (2,))]:
            with self.subTest(labels=selected), self.assertRaises(ValueError):
                self.save(image)
                load_mask(self.path, selected)

    def test_partial_label_match_does_not_silently_drop_a_region(self):
        data = np.ones((4, 4, 35), np.uint8)
        data[1, 1, -1] = 9
        self.save(data)
        self.assertTrue(load_mask(self.path, (1, 9)).data.all())
        with self.assertRaisesRegex(ValueError, "Missing labels.*8"):
            load_mask(self.path, (1, 8, 9))

    def test_bad_image_gives_a_command_line_error(self):
        self.path.write_bytes(b"invalid volume")
        bad = subprocess.run([ROOT / "run_workflow.sh", "mask", "--mask", self.path, "--out-dir", self.root],
                             cwd=self.root, capture_output=True, text=True, check=False)
        self.assertEqual(bad.returncode, 2)
        self.assertIn("error:", bad.stderr)
        self.assertNotIn("Traceback", bad.stderr)

    def test_absolute_position_after_crop_flip_oblique_and_micron_units(self):
        values = np.zeros((20, 29, 30), np.uint8)
        values[2:8, 10:19, 10:23] = 4
        values[11:17, 10:19, 10:23] = 8
        affine = np.array([[-2., .2, 0, 8], [0, .75, -.1, 4], [0, 0, 1, 19], [0, 0, 0, 1]])
        scaled = affine.copy()
        scaled[:3] *= 1000
        image = nib.Nifti1Image(values, scaled)
        image.header.set_xyzt_units("micron")
        nib.save(image, self.path)
        a, b = (load_mask(self.path, (i,)) for i in (4, 8))
        self.assertEqual(a.data.shape, (6, 9, 13))
        np.testing.assert_allclose(a.affine[:3, 3], nib.affines.apply_affine(affine, [2, 10, 10]))
        self.assertAlmostEqual(a.bounds.mean(0)[0] - b.bounds.mean(0)[0], 18, places=5)
        grid = Grid.covering([a, b], 96, 1, 0)
        self.assertFalse(np.any(grid.sample(a) & grid.sample(b)))
        self.assertAlmostEqual(grid.pitch, max(np.ptp(np.vstack([a.bounds, b.bounds]), axis=0)) / 96)

    def test_guard_unbounded_allocations(self):
        mask = Mask(np.ones((24, 24, 24), dtype=bool), np.eye(4))
        for pitch in (1e-307, 0.001, 0.0):
            with self.assertRaises(ValueError):
                Grid.covering([mask], 96, 2, 0, pitch)

    def test_surface_io_and_freesurfer_coordinates(self):
        sample = trimesh.creation.icosphere(subdivisions=2, radius=4)
        for suffix in ("stl", "ply", "obj"):
            path = self.root / ("source." + suffix)
            sample.export(path)
            actual, _ = load_surface(path)
            np.testing.assert_allclose(actual.bounds, sample.bounds)
        path = self.root / "sample.surf.gii.gz"
        arrays = [nib.gifti.GiftiDataArray(sample.vertices.astype(np.float32), intent="NIFTI_INTENT_POINTSET"),
                  nib.gifti.GiftiDataArray(sample.faces.astype(np.int32), intent="NIFTI_INTENT_TRIANGLE")]
        nib.save(nib.gifti.GiftiImage(darrays=arrays[::-1]), path)
        native, _ = load_surface(path)
        np.testing.assert_allclose(native.extents, sample.extents)
        pial, orig = self.root / "lh.pial", self.root / "orig.mgz"
        nib.freesurfer.io.write_geometry(str(pial), sample.vertices, sample.faces)
        affine = np.diag([1.25, 1.5, 0.75, 1.])
        affine[:3, 3] = [12, -9, 17]
        reference = nib.MGHImage(np.zeros((16, 20, 27), np.float32), affine)
        nib.save(reference, orig)
        recovered, _ = load_surface(pial, orig)
        expected = nib.affines.apply_affine(affine @ np.linalg.inv(reference.header.get_vox2ras_tkr()),
                                            sample.vertices)
        np.testing.assert_allclose(recovered.bounds, [expected.min(0), expected.max(0)], atol=1e-5)

    def test_reject_incomplete_or_invalid_triangle_data(self):
        for idx in ([0, 1, 2], [0, 1, 5], [0, -1, 2]):
            with self.assertRaises(ValueError):
                as_mesh(np.eye(3), np.array([idx]))
        with self.assertRaises(ValueError):
            as_mesh(np.eye(3) * np.nan, np.array([[0, 1, 2]]))

    def test_density_uses_area_not_triangle_count(self):
        m = trimesh.creation.icosphere(subdivisions=2, radius=6)
        grid = Grid.covering([m], 64, 4, 0)
        a, b = (surface_density(s, grid, 4) for s in (m, m.subdivide()))
        self.assertLess(float(np.mean(np.abs(a - b))), 0.002)

    def test_duplicate_inputs_rejected(self):
        m = np.ones((10, 10, 10), bool)
        with self.assertRaisesRegex(ValueError, "coincide"):
            separate(m, m.copy(), 2)

    def test_large_components_never_discarded(self):
        values = np.zeros((40, 20, 20), bool)
        values[2:14, 2:14, 2:14] = True
        values[22:34, 2:14, 2:14] = True
        mask = Mask(values, np.eye(4))
        grid = Grid.covering([mask], 64, 1, 0)
        with self.assertRaisesRegex(ValueError, "substantial shells"):
            mesh_from_volume(grid.sample(mask), grid, 1, .5, 3)
        result, _ = mesh_from_volume(grid.sample(mask), grid, 1, .5, 3, max_parts=2)
        self.assertEqual(result.body_count, 2)

    def opposing_blocks(self):
        grid = Grid(np.zeros(3), 1, (70, 66, 48))
        left = np.zeros(grid.shape, dtype=bool)
        right = left.copy()
        left[6:28, 6:60, 6:42] = True
        right[42:64, 6:60, 6:42] = True
        args = argparse.Namespace(cortex_sigma=1.8, cortex_level=.38, cortex_smooth=4, puff_mm=0)
        parts = {k: mesh_from_volume(m, grid, 1.8, .38, 4)[0] for k, m in enumerate([left, right])}
        return left, right, grid, args, parts

    def test_join_drops_a_weak_second_contact_but_rejects_a_persistent_tunnel(self):
        left, right, grid, args, parts = self.opposing_blocks()
        whole = left | right
        whole[24:46, 10:24, 15:33] = True
        whole[24:46, 42:48, 20:26] = True
        seam = np.zeros(grid.shape, dtype=np.float32)
        seam[31:39, 33:58] = 1
        joined, info = join_cortex(whole, grid, args, parts, seam * 2, seam)
        self.assertTrue(info["retained_medial_folds"])
        self.assertEqual(joined.euler_number, 2)
        self.assertEqual(joined.body_count, 1)
        whole[24:46, 42:52, 20:30] = True
        with self.assertRaisesRegex(ValueError, "tunnel"):
            join_cortex(whole, grid, args, parts, seam * 2, seam)
        with self.assertRaisesRegex(ValueError, "omitted"):
            join_cortex(left, grid, args, parts, None, None)

    def test_join_closes_a_narrow_tunnel_inside_a_broad_seam(self):
        left, right, grid, args, parts = self.opposing_blocks()
        whole = left | right
        whole[24:46, 10:56, 12:36] = True
        whole[32:38, 30:36, :] = False
        seam = np.zeros(grid.shape, dtype=np.float32)
        seam[29:43, 20:48] = 1
        result, info = join_cortex(whole, grid, args, parts, .97 * seam, seam)
        self.assertTrue(info["smoothed_seam"])
        self.assertLess(abs(info["seam_volume_change_pct"]), 5)
        self.assertEqual(result.euler_number, 2)
        self.assertEqual(stats(result)["self_intersection_pairs"], 0)

    def test_watertight_crossings_fail_and_clearance_preserves_inputs(self):
        a = trimesh.creation.icosphere(subdivisions=2, radius=4)
        b = a.copy().apply_translation([1.8, 7.2, 0])
        crossing = trimesh.util.concatenate([a, b])
        self.assertTrue(crossing.is_watertight)
        self.assertGreater(stats(crossing)["self_intersection_pairs"], 0)
        dest = self.root / "model.stl"
        on_bed(crossing, 1).export(dest)
        with self.assertRaisesRegex(ValueError, "intersecting"):
            checked_stl(dest, 2)
        original = b.vertices.copy()
        fixed, shift = display_pair(a, b, 0.1, 0)
        self.assertGreater(shift, .1)
        np.testing.assert_array_equal(b.vertices, original)
        on_bed(fixed, 1).export(dest)
        _, after = checked_stl(dest, 2)
        self.assertEqual(after["self_intersection_pairs"], 0)

    def test_failed_export_preserves_previous_complete_set(self):
        sphere = trimesh.creation.icosphere(subdivisions=1)
        invalid = trimesh.util.concatenate([sphere, sphere.copy().apply_translation([1.1, 0, 0])])
        dest = self.root / "a.stl"
        dest.write_bytes(b"previous")
        with self.assertRaises(ValueError):
            export_set(self.root, {"a": sphere, "b": invalid}, {}, scale=1, target_mm=None)
        self.assertEqual(dest.read_bytes(), b"previous")
        self.assertFalse((self.root / "b.stl").exists())
        self.assertFalse((self.root / "mesh_stats.json").exists())

    def test_pair_grounds_each_shell_even_for_vertical_input(self):
        a = trimesh.creation.icosphere(radius=4, subdivisions=1)
        for pos in ([7.9, 0, .8], [0, 0, 8]):
            b = a.copy().apply_translation(pos)
            joined, _ = display_pair(a, b, .1, 0)
            self.assertEqual(joined.body_count, 2)
            for part in joined.split(only_watertight=False, repair=False):
                self.assertAlmostEqual(float(part.bounds[0, 2]), 0)

    def test_saved_floating_shell_rejected_even_if_other_shell_is_grounded(self):
        sphere = trimesh.creation.icosphere(subdivisions=1)
        floating = sphere.copy().apply_translation([4, 0, 2])
        dest = self.root / "floating.stl"
        on_bed(trimesh.util.concatenate([sphere, floating]), 1).export(dest)
        with self.assertRaisesRegex(ValueError, "floating"):
            checked_stl(dest, 2)

    def test_two_regions_in_one_mask_can_be_rotated_and_grounded_independently(self):
        data = np.zeros((40, 30, 32), np.uint8)
        data[2:15, 2:12, 2:28] = 1
        data[22:37, 6:17, 5:30] = 1
        self.save(data)
        subprocess.run([ROOT / "run_workflow.sh", "mask", "--mask", self.path, "--out-dir", self.root,
                        "--species", "pig", "--resolution", "64", "--rotate-x", "-90", "--no-preview"],
                       cwd=self.root, check=True)
        report = self.root / "pig_brain_stats.json"
        self.assertEqual(json.loads(report.read_text())["rotation_x_deg"], -90)
        result = verify(report)["pig_brain"]
        self.assertEqual(result["components"], 2)
        self.assertLess(result["extents_mm"][2], 13)
        self.assertGreater(result["extents_mm"][1], 22)

    def test_pair_cli_and_report_round_trip(self):
        x, y, z = np.indices((36, 32, 30))
        s = ((x - 17.5) / 15) ** 2 + ((y - 16) / 13) ** 2 + ((z - 14) / 11) ** 2
        self.save(np.where(s < 1, np.where(x < 18, 4, 7), 0).astype(np.uint8))
        dest = self.root / "spaces in path"
        subprocess.run([ROOT / "run_workflow.sh", "surfaces", "--left-mask", self.path,
                        "--right-mask", self.path, "--left-labels", "4", "--right-labels", "7",
                        "--species", "rabbit", "--resolution", "64", "--out-dir", dest,
                        "--join", "--no-preview", "--target-mm", "85"], cwd=self.root, check=True)
        report = dest / "mesh_stats.json"
        result = verify(report)
        self.assertEqual(len(result), 4)
        self.assertEqual(result["rabbit_cortex_mask_both"]["components"], 2)
        self.assertEqual(result["rabbit_cortex_mask_joined"]["components"], 1)
        self.assertAlmostEqual(max(max(v["extents_mm"]) for v in result.values()), 85, places=4)
        self.assertNotIn(str(self.root), report.read_text())
        data = json.loads(report.read_text())
        data["meshes"]["rabbit_cortex_mask_lh"]["faces"] -= 1
        report.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "differs"):
            verify(report)

    def test_single_cli_nonstandard_species_and_preview(self):
        self.save(np.ones((9, 13, 18), np.uint8), np.diag([1.5, 1., .5, 1.]))
        subprocess.run([ROOT / "run_workflow.sh", "mask", "--mask", self.path, "--out-dir", self.root,
                        "--species", "ferret", "--target-mm", "80", "--resolution", "64"],
                       cwd=self.root, check=True)
        self.assertGreater((self.root / "ferret_brain_preview.png").stat().st_size, 1000)
        result = verify(self.root / "ferret_brain_stats.json")
        self.assertAlmostEqual(max(result["ferret_brain"]["extents_mm"]), 80, places=4)
