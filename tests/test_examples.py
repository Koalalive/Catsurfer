"""Regression checks for the public case gallery and CATLAS prints."""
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
from verify_exports import verify

EXAMPLES = ROOT / "exports" / "catlas_demo"
TWICE = ROOT / "exports" / "catlas_demo_x2"
DETAIL = ROOT / "exports" / "detail" / "cat"
EXPECTED = {"cat_cortex_pial_lh": 1, "cat_cortex_pial_rh": 1, "cat_cortex_pial_both": 2,
            "cat_cortex_pial_joined": 1, "cat_brain_whole": 1}


class PublishedCases(unittest.TestCase):
    def test_portable_3d_example_contains_only_the_four_catlas_pairs(self):
        docs = ROOT / "docs"
        templates = ROOT / "scripts" / "templates"
        page = (docs / "cat-3d.html").read_text(encoding="utf-8")
        data = page.split('id="data" type="application/json">')[1].split("</script>")[0]
        models = json.loads(data)
        self.assertEqual([m["fullness"] for m in models], [0, .5, 1, 1])
        self.assertEqual([round(m["pitch_mm"], 3) for m in models], [.266, .266, .266, .160])
        self.assertEqual([round(m["volume_change"], 2) for m in models], [-7.62, -4.12, -.47, -.18])
        for m in models:
            self.assertEqual((m["species"], m["source"]), ("cat", "CATLAS"))
            self.assertEqual(m["applied"], [m["fullness"]] * 2)
            self.assertNotIn("reference", m)
            pair, = m["files"]
            self.assertEqual(pair["key"], "both")
            self.assertNotIn("url", pair)
            self.assertGreater(pair["preview"]["vertices"], 0)
            self.assertGreater(pair["preview"]["relative_span"], 0)
        expected = (templates / "comparison.html").read_text(encoding="utf-8")
        expected = expected.replace("/*NAMES*/", (templates / "species.js").read_text(encoding="utf-8"))
        expected = expected.replace("/*VIEWER*/", (templates / "viewer.js").read_text(encoding="utf-8"))
        self.assertEqual(page.replace(data, "<!--MODELS-->"), expected)

    def test_fullness_comparisons_use_the_measured_surfaces(self):
        docs = ROOT / "docs"
        page = (docs / "compare.html").read_text(encoding="utf-8")
        cases = (docs / "CASES.md").read_text(encoding="utf-8")
        samples = json.loads(page.split('id="fit-data">', 1)[1].split("</script>", 1)[0])
        self.assertCountEqual((s["id"] for s in samples), ["cat", "human", "macaque", "dog-t1", "pig"])
        with (docs / "surface_fit.csv").open(encoding="utf-8", newline="") as stream:
            records = [r for r in csv.DictReader(stream) if r["版本"] == "标准"]
        with (docs / "print_checks.csv").open(encoding="utf-8", newline="") as stream:
            published = {r["文件名"]: r for r in csv.DictReader(stream)
                         if r["版本"] == "标准" and "_pial_" in r["文件名"] and float(r["打印倍率"]) != 2}
        self.assertEqual(len(records), 20)
        for sample in samples:
            key = sample["id"]
            species = key.split("-")[0]
            with self.subTest(case=key):
                photos = []
                for flag, phase in enumerate(("before", "after")):
                    photo = f"cases/{key}-{phase}.jpg"
                    self.assertIn(f"]({photo})", cases)
                    with Image.open(docs / photo) as image:
                        image.load()
                        photos.append(image.size)
                    sides = [r for r in records if r["物种"] == species and int(r["fullness"]) == flag]
                    self.assertCountEqual((r["半球"] for r in sides), ["lh", "rh"])
                    for row in sides:
                        distance = (float(row["输入到成品平均距离 (mm)"]) + float(row["成品到输入平均距离 (mm)"])) / 2
                        self.assertAlmostEqual(float(row["双向平均距离 (mm)"]), distance, places=6)
                        if flag:
                            printed = published[row["文件名"]]
                            self.assertEqual(printed["SHA-256"], row["SHA-256"])
                            self.assertEqual(printed["三角面数"], row["成品面数"])
                    measured = sum(float(r["双向平均距离 (mm)"]) for r in sides) / 2
                    reference = sum(float(r["输入体积 (mm³)"]) for r in sides)
                    output = sum(float(r["成品体积 (mm³)"]) for r in sides)
                    self.assertAlmostEqual(sample[phase][0], measured, places=6)
                    self.assertAlmostEqual(sample[phase][1], 100 * (output / reference - 1), places=4)
                self.assertEqual(photos[0], photos[1])
                both = published[f"{species}_cortex_pial_both.stl"]
                self.assertEqual(sample["after"][2], float(both["相邻面夹角 P95 (°)"]))
                self.assertLess(sample["after"][0], sample["before"][0])
                self.assertLess(abs(sample["after"][1]), abs(sample["before"][1]))
                old, new = sample["before"], sample["after"]
                self.assertIn(f"| {old[1]:.2f}% → {new[1]:.2f}% | {old[0]:.3f} → {new[0]:.3f} "
                              f"| {old[2]:.2f}° → {new[2]:.2f}° |", cases)

    def test_detail_table_matches_independent_hemisphere_and_slice_records(self):
        docs = ROOT / "docs"
        page = (docs / "CASES.md").read_text(encoding="utf-8")
        with (docs / "surface_fit.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        with (docs / "print_checks.csv").open(encoding="utf-8", newline="") as stream:
            checks = {(r["版本"], r["文件名"]): r for r in csv.DictReader(stream)
                      if r["版本"] == "精细" or float(r["打印倍率"]) != 2}
        self.assertEqual(len(rows), 24)
        for species, label in (("cat", "猫"), ("human", "人脑")):
            for kind in ("标准", "精细"):
                sides = [r for r in rows if r["版本"] == kind and r["物种"] == species and r["fullness"] == "1"]
                self.assertCountEqual((r["半球"] for r in sides), ["lh", "rh"])
                for r in sides:
                    self.assertEqual(r["SHA-256"], checks[kind, r["文件名"]]["SHA-256"])
                if kind == "精细":
                    self.assertTrue(all(r["采样点数"] == "320" for r in sides))
                distance = sum(float(r["双向平均距离 (mm)"]) for r in sides) / 2
                volume = sum(float(r["成品体积 (mm³)"]) for r in sides) / sum(float(r["输入体积 (mm³)"]) for r in sides)
                area = sum(float(r["成品面积 (mm²)"]) for r in sides) / sum(float(r["输入面积 (mm²)"]) for r in sides)
                angle = float(checks[kind, f"{species}_cortex_pial_both.stl"]["相邻面夹角 P95 (°)"])
                row = f"| {label} · {kind}版 | {distance:.3f} | {100*(volume-1):.2f}% | {100*area:.2f}% | {angle:.3f}° |"
                self.assertIn(row.replace("-", "−"), page)

    def test_detail_views_link_to_full_resolution_renders(self):
        docs = ROOT / "docs"
        cases = (docs / "CASES.md").read_text(encoding="utf-8")
        gallery = cases.split("\n## 精细版猫脑与人脑\n")[1].partition("\n## ")[0]
        for species, label in (("cat", "猫脑"), ("human", "人脑")):
            section = gallery.split(f"\n### {label}精细版\n")[1].partition("\n### ")[0]
            photos = re.findall(r'<a href="([^"]+)"><img src="\1" ', section)
            views = ("oblique", "dorsal", "side", "macro")
            self.assertEqual(photos, [f"cases/{species}-fine-{v}.jpg" for v in views])
            for photo in photos:
                with self.subTest(photo=photo), Image.open(docs / photo) as image:
                    image.load()
                    self.assertEqual(image.size, (2560, 1843))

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
                self.assertEqual(photos, [f"{prefix}-{v}.jpg" for v in views])
                for path in [ROOT / thumbnail, *(ROOT / "docs" / p for p in photos)]:
                    with Image.open(path) as image:
                        image.load()

    def test_case_measurements_match_the_print_log(self):
        cases = (ROOT / "docs/CASES.md").read_text(encoding="utf-8")
        with (ROOT / "docs/print_checks.csv").open(encoding="utf-8", newline="") as stream:
            records = list(csv.DictReader(stream))
        self.assertEqual(len(records), 47)
        self.assertEqual(sum(r["版本"] == "精细" for r in records), 8)
        self.assertEqual(sum(int(r["闭合实体数"]) for r in records), 57)
        self.assertEqual(sum(int(r["三角面数"]) for r in records), 29_460_240)
        self.assertEqual(len({r["SHA-256"] for r in records}), 47)
        self.assertTrue(all(int(r["自交面元对"]) == 0 and int(r["有效轮廓层数"]) > 0 for r in records))
        for r in records:
            if not r["文件名"].endswith(("_both.stl", "_cortex.stl")):
                continue
            if r["版本"] == "标准" and r["来源"] == "CATLAS" and float(r["打印倍率"]) == 2:
                continue
            with self.subTest(mesh=r["文件名"], edition=r["版本"]):
                marker = f"`{r['文件名']}`"
                scope = cases.split("## 精细版猫脑与人脑")[int(r["版本"] == "精细")]
                self.assertIn(marker, scope)
                section = scope.partition(marker)[2].partition("\n## ")[0].partition("\n### ")[0]
                size = " × ".join(f"{float(r[key]):.2f}" for key in ("长 X (mm)", "宽 Y (mm)", "高 Z (mm)"))
                self.assertIn(f"{size} mm", section)
                self.assertIn(f"{int(r['三角面数']):,} 个三角面", section)
                self.assertIn(f"{r['闭合实体数']} 个实体", section)
                self.assertIn(f"{r['有效轮廓层数']} 层有效轮廓", section)


class CatlasExamples(unittest.TestCase):
    def test_detail_print_is_the_checked_320_sample_joined_file(self):
        with (ROOT / "docs/print_checks.csv").open(encoding="utf-8", newline="") as stream:
            row, = (r for r in csv.DictReader(stream) if r["版本"] == "精细" and r["物种"] == "cat"
                    and r["文件名"].endswith("_joined.stl"))
        with (DETAIL / row["文件名"]).open("rb") as stream:
            self.assertEqual(hashlib.file_digest(stream, "sha256").hexdigest(), row["SHA-256"])
        info = verify(DETAIL / "joined.json")["cat_cortex_pial_joined"]
        self.assertEqual(info["faces"], int(row["三角面数"]))
        self.assertEqual((info["components"], info["euler_number"]), (1, 2))

    def test_printed_volume_tracks_the_reference_at_both_scales(self):
        for folder in (EXAMPLES, TWICE):
            report = json.loads((folder / "mesh_stats.json").read_text())
            info = report["cortex"]
            self.assertEqual(info["fullness"], 1)
            for part in ("lh", "rh", "joined"):
                fit = info[part]["fullness"]
                self.assertEqual(fit["applied"], 1)
                self.assertLessEqual(fit["max_displacement_mm"], 5 * info["voxel_size_mm"])
            source = sum(hemi["volume_mm3"] for hemi in info["raw_stats"].values())
            volume = report["meshes"]["cat_cortex_pial_both"]["volume_mm3"] / report["scale"]**3
            self.assertLess(abs(volume / source - 1), .01)

    def test_print_records_identify_the_published_files(self):
        with (ROOT / "docs/print_checks.csv").open(encoding="utf-8", newline="") as stream:
            records = [r for r in csv.DictReader(stream) if r["来源"] == "CATLAS" and r["版本"] == "标准"]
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
