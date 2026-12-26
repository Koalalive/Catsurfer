import base64
import json
import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import unquote

import numpy as np
import trimesh

from scripts.catalog import build
from scripts.mesh_preview import pack


class CatalogTests(unittest.TestCase):
    def test_split_view_only_embeds_matching_pairs_in_native_units(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "split.html"
            reports = []
            sphere = trimesh.creation.icosphere(subdivisions=2, radius=5)
            original = trimesh.util.concatenate([sphere.copy().apply_translation([x, 0, 0]) for x in (-6, 6)])
            for i, scale in enumerate((1, 2)):
                folder = root / f"private-{i}"
                folder.mkdir()
                model = original.copy().apply_scale(scale)
                path = folder / "cat_cortex_pial_both.stl"
                model.export(path)
                pair = {"file": path.name, "components": 2, "volume_mm3": model.volume,
                        "faces": len(model.faces), "extents_mm": model.extents.tolist()}
                cortex = {"preserve_folds": True, "voxel_size_mm": .25, "lh": {}, "rh": {},
                          "raw_stats": {k: {"volume_mm3": sphere.volume} for k in ("lh", "rh")}}
                if i:
                    cortex.update(fullness=1, lh={"fullness": {"applied": 1}}, rh={"fullness": {"applied": .5}})
                report = {"species": "cat", "scale": scale, "units": "mm", "cortex": cortex,
                          "meshes": {"both": pair, "ignored": {"file": "absent_whole.stl"}}}
                reports.append(folder / "mesh_stats.json")
                reports[-1].write_text(json.dumps(report))
            self.assertEqual(build(reports, out, compare=True), 2)
            html = out.read_text(encoding="utf-8")
            self.assertNotIn("private-", html)
            self.assertNotIn("absent_whole", html)
            self.assertIn("gl.scissor(", html)
            sets = json.loads(html.split('id="data" type="application/json">')[1].split("</script>")[0])
            self.assertEqual([s["applied"] for s in sets], [[0, 0], [1, .5]])
            previews = []
            for item in sets:
                self.assertNotIn("reference", item)
                self.assertNotIn("url", item["files"][0])
                self.assertAlmostEqual(item["volume_change"], 0)
                previews.append(item["files"][0]["preview"])
            self.assertEqual(previews[0]["relative_span"], previews[1]["relative_span"])
            with self.assertRaisesRegex(ValueError, "at least two"):
                build(reports[:1], out, compare=True)
            reports[-1].write_text(json.dumps({**report, "rotation_x_deg": 90}))
            with self.assertRaisesRegex(ValueError, "same source"):
                build(reports, out, compare=True)
            cortex["raw_stats"]["lh"]["volume_mm3"] *= 1.1
            reports[-1].write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, "same source"):
                build(reports, out, compare=True)
            self.assertEqual(out.read_text(encoding="utf-8"), html)

    def test_identical_geometry_reuses_lighting_but_still_checks_each_report(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            mesh = trimesh.creation.icosphere(subdivisions=2, radius=10)
            saved = {"faces": len(mesh.faces), "components": 1, "extents_mm": mesh.extents.tolist()}
            cache = {}
            first, second = root / "a.stl", root / "b.stl"
            mesh.export(first)
            mesh.export(second)
            initial = pack(first, saved, cache)
            initial["relative_span"] = .8
            repeat = pack(second, saved, cache)
            self.assertEqual(len(cache), 1)
            self.assertEqual(initial["bytes"], repeat["bytes"])
            self.assertNotIn("relative_span", repeat)
            with self.assertRaisesRegex(ValueError, "differs"):
                pack(second, {**saved, "components": 2}, cache)
            with self.assertRaisesRegex(ValueError, "differs"):
                pack(second, {**saved, "volume_mm3": mesh.volume * .98}, cache)
            mesh.apply_scale(2).export(second)
            large = pack(second, {**saved, "extents_mm": mesh.extents.tolist()}, cache)
            self.assertEqual(len(cache), 1)
            self.assertEqual(initial["bytes"], large["bytes"])
            self.assertEqual(large["diameter_mm"], initial["diameter_mm"] * 2)
            self.assertEqual(large["span_mm"], initial["span_mm"] * 2)

    def test_restoration_comparison_preserves_native_size_with_different_print_scales(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "details.html"
            reports = []
            for i, (atlas, amount, radius, scale) in enumerate((
                ("A", None, 8, 2), ("A", 0.5, 9, 1), ("A", 1, 10, 1.5), ("B", 1, 12, 1),
            )):
                folder = root / str(i)
                folder.mkdir()
                model = trimesh.creation.icosphere(subdivisions=2, radius=radius * scale)
                stl = folder / "cat_cortex_pial_lh.stl"
                model.export(stl)
                item = {"file": stl.name, "faces": len(model.faces), "components": 1,
                        "extents_mm": model.extents.tolist()}
                data = {"units": "mm", "scale": scale, "species": "cat", "atlas": atlas,
                        "cortex": {"preserve_folds": True}, "meshes": {"lh": item}}
                if amount is not None:
                    data["cortex"]["fullness"] = amount
                report = folder / "mesh_stats.json"
                report.write_text(json.dumps(data))
                reports.append(report)
            build(reports, out, interactive=True)
            models = json.loads(out.read_text().split('id="data" type="application/json">')[1].split("</script>")[0])
            self.assertEqual([s["fullness"] for s in models], [0, .5, 1, 1])
            for s, ratio in zip(models[:3], [.8, .9, 1], strict=True):
                self.assertEqual(s["compare"], ["fullness"])
                self.assertAlmostEqual(s["files"][0]["preview"]["relative_span"], ratio, places=6)
            self.assertNotIn("compare", models[-1])
            self.assertNotIn("relative_span", models[-1]["files"][0]["preview"])

    def test_same_scale_catlas_prints_can_be_selected_by_voxel_spacing(self):
        exports = Path(__file__).resolve().parents[1] / "exports"
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "compare.html"
            build([exports / "catlas_demo_x2", exports / "detail/cat/joined.json"], out)
            models = json.loads(out.read_text().split('id="data" type="application/json">')[1].split("</script>")[0])
            self.assertTrue(all(s["scale"] == 2 and s["compare"] == ["pitch_mm"] for s in models))
            self.assertGreater(models[0]["pitch_mm"], models[1]["pitch_mm"])
            self.assertEqual([f["key"] for f in models[1]["files"]], ["joined"])

    def test_embedded_preview_round_trip_and_source_stl_unchanged(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            stl = root / "small.stl"
            model = trimesh.creation.icosphere(subdivisions=2, radius=10)
            model.apply_translation([0, 0, 10])
            model.export(stl)
            original = stl.read_bytes()
            data = {"units": "mm", "scale": 1, "species": "mouse",
                    "mesh": {"file": stl.name, "faces": len(model.faces), "components": 1,
                             "extents_mm": model.extents.tolist()}}
            report = root / "small_stats.json"
            out = root / "gallery.html"
            report.write_text(json.dumps(data))
            build([root], out, interactive=True)
            html = out.read_text(encoding="utf-8")
            self.assertIn("function createViewer", html)
            payload = re.search(r'<script id="data" type="application/json">(.*?)</script>', html)
            preview = json.loads(payload.group(1))[0]["files"][0]["preview"]
            n = preview["vertices"]
            raw = base64.b64decode(preview["bytes"], validate=True)
            self.assertEqual(n, len(model.vertices))
            vertices = np.frombuffer(raw, dtype=[("xyz", "<i2", 3), ("lighting", "i1", 4)], count=n)
            faces = np.frombuffer(raw, dtype="<u2", offset=n * 10).reshape(-1, 3)
            self.assertEqual(len(faces), len(model.faces))
            self.assertLess(faces.max(), n)
            self.assertTrue((vertices["lighting"][:, 3] >= 0).all())
            decoded = trimesh.Trimesh(vertices["xyz"] / 32767 * 10, faces, process=False)
            self.assertTrue(decoded.is_volume)
            self.assertAlmostEqual(decoded.volume / model.volume, 1, places=4)
            self.assertEqual(stl.read_bytes(), original)
            data["mesh"]["extents_mm"][0] += 1
            report.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "differs"):
                build([root], out, interactive=True)

    def test_public_models_use_relative_links(self):
        root = Path(__file__).resolve().parents[1]
        original, doubled = (root / "exports" / name for name in ("catlas_demo", "catlas_demo_x2"))
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "catalog.html"
            self.assertEqual(build([original, doubled, original], out), 2)
            html = out.read_text(encoding="utf-8")
            payload = re.search(r'<script id="data" type="application/json">(.*?)</script>', html)
            sets = json.loads(payload.group(1))
            self.assertEqual([s["scale"] for s in sets], [1, 2])
            self.assertTrue((out.parent / unquote(sets[0]["blend"])).is_file())
            self.assertIsNone(sets[1]["blend"])
            self.assertEqual(len(sets[0]["files"]), 5)
            for model in sets:
                self.assertNotIn("compare", model)
                for f in model["files"]:
                    link = Path(unquote(f["url"]))
                    self.assertFalse(link.is_absolute())
                    self.assertTrue((out.parent / link).is_file())

    def test_missing_files_path_traversal_and_escaped_metadata(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "my test"
            root.mkdir()
            out = Path(tmp) / "list.html"
            data = {"units": "mm", "scale": 1, "species": "ferret", "atlas": "</script><script>oops()",
                    "mesh": {"file": "../missing.stl", "faces": 20, "extents_mm": [1, 2, 3]}}
            report = root / "ferret_stats.json"
            report.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "Invalid export filename"):
                build([report], out)
            data["mesh"]["file"] = "ferret.stl"
            report.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "Missing STL"):
                build([report], out)
            (root / "ferret.stl").write_bytes(b"test")
            build([report], out)
            html = out.read_text(encoding="utf-8")
            self.assertIn("my%20test/ferret.stl", html)
            self.assertNotIn("</script><script>oops()", html)
