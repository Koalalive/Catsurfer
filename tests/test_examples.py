"""Regression checks for the public case gallery and the two CATLAS print sets."""
import csv
import hashlib
import json
import re
import unittest

import numpy as np
from PIL import Image

from tests import ROOT

# isort: split
from mesh_core import checked_stl

EXAMPLES = ROOT / "exports" / "catlas_demo"
TWICE = ROOT / "exports" / "catlas_demo_x2"
EXPECTED = {"cat_cortex_pial_lh": 1, "cat_cortex_pial_rh": 1, "cat_cortex_pial_both": 2,
            "cat_cortex_pial_joined": 1, "cat_brain_whole": 1}


class PublishedCases(unittest.TestCase):
    def test_gallery_covers_every_input_with_four_views(self):
        home = (ROOT / "README.md").read_text(encoding="utf-8")
        cases = (ROOT / "docs/CASES.md").read_text(encoding="utf-8")
        cards = re.findall(r'href="docs/CASES\.md#([^"]+)"[^>]*>\s*<img [^>]*src="([^"]+)"', home)
        expected = {"human", "macaque", "cat", "dog-t1", "dog", "pig", "rabbit", "mouse", "rat"}
        self.assertCountEqual((path for _, path in cards), (f"docs/cases/{k}-oblique.jpg" for k in expected))
        sections = {s.splitlines()[0]: s for s in cases.split("\n## ")[1:]}
        for title, thumbnail in cards:
            with self.subTest(case=title):
                self.assertIn(title, sections)
                photos = re.findall(r'<a href="([^"]+)"><img src="\1" ', sections[title])
                prefix = thumbnail.removeprefix("docs/").removesuffix("-oblique.jpg")
                views = ("oblique", "dorsal", "side", "macro")
                if prefix == "cases/cat":
                    self.assertEqual(photos, [f"../exports/catlas_demo/cat_cortex_pial_both_{v}.png" for v in views])
                else:
                    self.assertEqual(photos, [f"{prefix}-{v}.jpg" for v in views])
                for path in [ROOT / thumbnail, *(ROOT / "docs" / p for p in photos)]:
                    with Image.open(path) as image:
                        image.load()

    def test_case_measurements_match_the_print_log(self):
        cases = (ROOT / "docs/CASES.md").read_text(encoding="utf-8")
        with (ROOT / "docs/print_checks.csv").open(encoding="utf-8", newline="") as stream:
            records = list(csv.DictReader(stream))
        self.assertEqual(len(records), 39)
        self.assertEqual(sum(int(r["闭合实体数"]) for r in records), 47)
        self.assertTrue(all(int(r["自交面元对"]) == 0 and int(r["有效轮廓层数"]) > 0 for r in records))
        for r in records:
            if not r["文件名"].endswith(("_both.stl", "_cortex.stl")):
                continue
            if r["来源"] == "CATLAS" and float(r["打印倍率"]) == 2:
                continue
            with self.subTest(mesh=r["文件名"]):
                marker = f"`{r['文件名']}`"
                self.assertIn(marker, cases)
                section = cases.partition(marker)[2].partition("\n## ")[0]
                size = " × ".join(f"{float(r[key]):.2f}" for key in ("长 X (mm)", "宽 Y (mm)", "高 Z (mm)"))
                self.assertIn(f"{size} mm", section)
                self.assertIn(f"{int(r['三角面数']):,} 个三角面", section)
                self.assertIn(f"{r['闭合实体数']} 个实体", section)
                self.assertIn(f"{r['有效轮廓层数']} 层有效轮廓", section)


class CatlasExamples(unittest.TestCase):
    def test_print_records_identify_the_published_files(self):
        with (ROOT / "docs/print_checks.csv").open(encoding="utf-8", newline="") as stream:
            records = [r for r in csv.DictReader(stream) if r["来源"] == "CATLAS"]
        self.assertEqual(len(records), 2 * len(EXPECTED))
        hashes = {(float(r["打印倍率"]), r["文件名"]): r["SHA-256"] for r in records}
        for folder, scale in ((EXAMPLES, 1), (TWICE, 2)):
            for name in EXPECTED:
                file = folder / f"{name}.stl"
                with file.open("rb") as stream:
                    self.assertEqual(hashlib.file_digest(stream, "sha256").hexdigest(), hashes[scale, file.name])

    def test_both_sets_are_printable_and_match_reports(self):
        for folder, scale in ((EXAMPLES, 1), (TWICE, 2)):
            data = json.loads((folder / "mesh_stats.json").read_text())
            self.assertEqual(data["scale"], scale)
            self.assertEqual(data["units"], "mm")
            self.assertEqual(data["atlas"], "CATLAS")
            self.assertEqual(set(data["meshes"]), set(EXPECTED))
            for name, parts in EXPECTED.items():
                with self.subTest(scale=scale, model=name):
                    mesh, actual = checked_stl(folder / (name + ".stl"), parts)
                    saved = data["meshes"][name]
                    self.assertEqual(actual["faces"], saved["faces"])
                    self.assertEqual(actual["self_intersection_pairs"], 0)
                    self.assertEqual(actual["euler_number"], 2 * parts)
                    self.assertLess(actual["dihedral_deg"]["p95"], 7.0)
                    np.testing.assert_allclose(actual["extents_mm"], saved["extents_mm"], atol=1e-5)
                    if parts > 1:
                        for part in mesh.split(only_watertight=False, repair=False):
                            self.assertAlmostEqual(float(part.bounds[0, 2]), 0, places=5)

    def test_scale_doubles_every_stored_vertex(self):
        # STL has an 80-byte header, count, then 50-byte normal/vertices/attribute records.
        dtype = np.dtype([("normal", "<f4", 3), ("vertices", "<f4", (3, 3)), ("tag", "<u2")])
        for name in EXPECTED:
            with self.subTest(model=name):
                a, b = (np.memmap(folder / (name + ".stl"), dtype=dtype, mode="r", offset=84)
                        for folder in (EXAMPLES, TWICE))
                np.testing.assert_array_equal(a["vertices"] * 2, b["vertices"])
