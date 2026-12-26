import argparse
import json
import subprocess
import unittest
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import trimesh

from tests import ROOT
from tests.measure_fit import distances, measure, native_mesh

# isort: split
from export_printable import add_export_options, printable_cortex, validate_export
from fullness import restore_fullness
from mesh_core import on_bed, stats


class FullnessTests(unittest.TestCase):
    def test_export_warns_only_about_parts_with_a_reduced_correction(self):
        applied = {"lh": 1, "rh": .5, "joined": 0}
        details = {k: {"fullness": {"applied": v}} for k, v in applied.items()}
        result = (dict.fromkeys(applied), {**details, "fullness": 1}, .2)
        with patch("export_printable.cortex", return_value=result), patch("sys.stderr", new=StringIO()) as log:
            self.assertEqual(printable_cortex(argparse.Namespace()), result)
        warnings = log.getvalue()
        self.assertNotIn("Warning: lh", warnings)
        self.assertRegex(warnings, r"Warning: rh .*Applied 0\.5 ")
        self.assertRegex(warnings, r"Warning: joined .*Applied 0 ")

    def test_sampling_tunnel_retries_both_sides_only_with_a_preset_fallback(self):
        args = argparse.Namespace(cortex_sigma=5.5, fallback_sigma=6.5)
        defective = ({"lh": 1, "rh": 2}, {"lh": {}, "rh": {"extra_tunnels": 1}}, .16)
        corrected = ({"lh": 3, "rh": 4}, {"lh": {}, "rh": {}}, .16)
        with patch("export_printable.cortex", side_effect=[defective, corrected]) as build:
            pieces, report, _ = printable_cortex(args)
            self.assertEqual([call.args[0].cortex_sigma for call in build.call_args_list], [5.5, 6.5])
        self.assertEqual(report["tunnel_retry_from_sigma_vox"], 5.5)
        self.assertEqual(args.cortex_sigma, 5.5)
        self.assertEqual(pieces, corrected[0])
        del args.fallback_sigma
        with patch("export_printable.cortex", return_value=defective) as build, \
                patch("sys.stderr", new=StringIO()) as warning:
            self.assertEqual(printable_cortex(args), defective)
            build.assert_called_once_with(args)
            self.assertIn("rh gained a tunnel", warning.getvalue())

    def test_fit_restores_native_coordinates_only_for_the_matching_print(self):
        source = trimesh.creation.icosphere(subdivisions=2, radius=5)
        source.vertices = source.vertices * [1, 1.2, .9] + [18, -31, 12]
        rotation = trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0]).round()
        fine = source.copy().apply_transform(rotation)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "left.stl"
            on_bed(fine, 2.7).export(path)
            actual = native_mesh(path, fine, 2.7, -90)
            mean, p95 = distances(source, actual)
            self.assertLess(max(mean, p95), 1e-6)
            with self.assertRaisesRegex(ValueError, "differs"):
                native_mesh(path, fine, 2.6, -90)

    def test_surface_cli_keeps_the_original_reference_and_fits_the_join(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            sphere = trimesh.creation.icosphere(subdivisions=3, radius=8)
            for name, x in (("left", -7.6), ("right", 7.6)):
                sphere.copy().apply_translation([x, 0, 0]).export(folder / f"{name}.stl")
            reports = []
            for options in (["--fullness", "0"], []):
                dest = folder / str(len(reports))
                subprocess.run([ROOT / "run_workflow.sh", "surfaces", "--left-surface", "left.stl",
                                "--right-surface", "right.stl", "--preserve-folds", "--join",
                                "--resolution", "64", "--no-preview", "--out-dir", dest, *options],
                               cwd=folder, check=True)
                reports.append(json.loads((dest / "mesh_stats.json").read_text()))
            old, new = reports
            self.assertEqual(old["cortex"]["fullness"], 0)
            self.assertEqual(new["cortex"]["fullness"], 1)
            self.assertEqual(old["cortex"]["raw_stats"], new["cortex"]["raw_stats"])
            self.assertAlmostEqual(new["cortex"]["raw_stats"]["lh"]["volume_mm3"], sphere.volume, places=3)
            for key in ("lh", "rh", "joined"):
                self.assertNotIn("fullness", old["cortex"][key])
                fit = new["cortex"][key]["fullness"]
                self.assertGreater(fit["applied"], 0)
                v = fit["target_volume_mm3"]
                self.assertLess(abs(fit["control_volume_after_mm3"] - v),
                                abs(fit["control_volume_before_mm3"] - v))
            for name, item in new["meshes"].items():
                self.assertEqual(item["self_intersection_pairs"], 0)
                self.assertEqual(item["faces"], old["meshes"][name]["faces"])
                self.assertEqual(item["euler_number"], old["meshes"][name]["euler_number"])
            options = argparse.Namespace(folder=dest, subject_dir=None, fsaverage5=False, resolution=64,
                                         surfaces=(folder / "left.stl", folder / "right.stl"))
            for row in measure(options):
                name = f"cat_cortex_pial_{row['hemi']}"
                self.assertAlmostEqual(row["source_mm3"], sphere.volume, places=3)
                self.assertAlmostEqual(row["print_mm3"], new["meshes"][name]["volume_mm3"], places=4)
                self.assertGreater(row["mean_bidirectional_mm"], 0)

    def test_surface_defaults_and_conflicting_options(self):
        parser = argparse.ArgumentParser()
        add_export_options(parser)
        parser.set_defaults(left_mask=None)

        def parse(*argv):
            args = parser.parse_args(argv)
            validate_export(args)
            return args.fullness

        self.assertEqual(parse(), 0)
        self.assertEqual(parse("--preserve-folds"), 1)
        self.assertEqual(parse("--preserve-folds", "--fullness", "0"), 0)
        self.assertEqual(parse("--preserve-folds", "--fullness", "0.6"), 0.6)
        self.assertEqual(parse("--preserve-folds", "--puff-mm", "1"), 0)
        for args in (["--fullness", "1"], ["--preserve-folds", "--fullness", "1.01"],
                     ["--preserve-folds", "--fullness", "1", "--puff-mm", "1"]):
            with self.subTest(args=args), self.assertRaisesRegex(ValueError, "--fullness"):
                parse(*args)

    def test_rounds_a_local_crest_without_expanding_the_far_side(self):
        control = trimesh.creation.icosphere(subdivisions=4, radius=10)
        original = control.vertices.copy()
        source = control.copy()
        radius_sq = ((original - [2, 3, 9.5]) ** 2).sum(axis=1)
        source.vertices = original * (1 + .12 * np.exp(-radius_sq / 14))[:, None]
        target = source.vertices.copy()
        result, info = restore_fullness(control, source, .25, 1)
        half, _ = restore_fullness(control, source, .25, .5)
        off, _ = restore_fullness(control, source, .25, 0)
        self.assertEqual(info["applied"], 1)
        self.assertLess(abs(source.volume - result.volume), .1 * abs(source.volume - control.volume))
        delta = np.linalg.norm(result.vertices - original, axis=1)
        self.assertGreater(delta.max(), .7)
        self.assertLess(delta[original[:, 2] < -2].max(), .001)
        np.testing.assert_allclose(half.vertices, (original + result.vertices) / 2)
        np.testing.assert_array_equal(off.vertices, original)
        np.testing.assert_array_equal(control.vertices, original)
        np.testing.assert_array_equal(source.vertices, target)
        np.testing.assert_array_equal(result.faces, control.faces)
        self.assertEqual(stats(result)["self_intersection_pairs"], 0)

    def test_equal_volume_can_still_need_a_local_shape_correction(self):
        control = trimesh.creation.icosphere(subdivisions=3, radius=10)
        source = control.copy()
        source.vertices = control.vertices * [1.07, .95, 1 / (1.07 * .95)]
        self.assertAlmostEqual(control.volume, source.volume)
        result, _ = restore_fullness(control, source, .25, 1)
        self.assertGreater(result.extents[0], control.extents[0])
        self.assertLess(result.extents[1], control.extents[1])
        self.assertLess(abs(result.volume / source.volume - 1), .001)
        denser, _ = restore_fullness(control, source.subdivide(), .25, 1)
        np.testing.assert_allclose(denser.vertices, result.vertices, atol=.025)
        # Small native coordinates with a shifted scanner origin, same relative pitch.
        offset = np.array([120, -15, 18])
        a, b = (m.copy().apply_scale(.03).apply_translation(offset) for m in (control, source))
        small, _ = restore_fullness(a, b, .25 * .03, 1)
        np.testing.assert_allclose((small.vertices - offset) / .03, result.vertices, atol=.01)

    def test_unrelated_or_oppositely_facing_samples_cannot_inflate_a_mesh(self):
        control = trimesh.creation.icosphere(subdivisions=2, radius=5)
        wrong = control.copy().apply_scale(1.05)
        wrong.invert()
        for source in (wrong, control.copy().apply_translation([25, 0, 0])):
            result, info = restore_fullness(control, source, .25, 1)
            self.assertEqual(info["max_displacement_mm"], 0)
            np.testing.assert_array_equal(result.vertices, control.vertices)

    def test_intersecting_step_is_backed_off_and_can_fall_back(self):
        left = trimesh.creation.icosphere(subdivisions=2, radius=1)
        right = left.copy()
        mesh = trimesh.util.concatenate([left.apply_translation([-1.15, 0, 0]),
                                         right.apply_translation([1.15, 0, 0])])
        # Move facing sheets close enough to intersect without reversing a normal.
        shift = np.zeros_like(mesh.vertices)
        shift[:, 0] = -.24 * np.sign(mesh.vertices[:, 0])
        for step, applied in ((shift, .5), (shift * 4, 0)):
            with patch("fullness._balanced_step", return_value=step):
                result, info = restore_fullness(mesh, mesh, .5, 1)
            self.assertEqual(info["applied"], applied)
            np.testing.assert_allclose(result.vertices, mesh.vertices + step * applied)
            self.assertEqual(stats(result)["self_intersection_pairs"], 0)
