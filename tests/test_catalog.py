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


class CatalogTests(unittest.TestCase):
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
