"""Regression checks against the two CATLAS sets distributed with the repository."""
import csv
import hashlib
import json
import unittest

import numpy as np

from tests import ROOT

# isort: split
from mesh_core import checked_stl

EXAMPLES = ROOT / "exports" / "catlas_demo"
TWICE = ROOT / "exports" / "catlas_demo_x2"
EXPECTED = {"cat_cortex_pial_lh": 1, "cat_cortex_pial_rh": 1, "cat_cortex_pial_both": 2,
            "cat_cortex_pial_joined": 1, "cat_brain_whole": 1}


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
