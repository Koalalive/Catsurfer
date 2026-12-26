#!/usr/bin/env python3
"""Build an offline catalog linking selected local STL, preview and Blender files."""
from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
from urllib.parse import quote


def read_set(report: Path, output: Path, interactive: bool = False):
    data = json.loads(report.read_text(encoding="utf-8"))
    if data["units"] != "mm":
        raise ValueError("Expected export units in mm")

    def link(filename: str):
        if not re.fullmatch(r"[A-Za-z0-9_-]+\.(?:stl|png|blend)", filename):
            raise ValueError(f"Invalid export filename in {report.name}")
        path = report.parent / filename
        if path.is_file():
            relative = os.path.relpath(path.resolve(), output.parent.resolve())
            return quote(Path(relative).as_posix())
        return None

    single = "mesh" in data
    meshes = [data["mesh"]] if single else list(data["meshes"].values())
    files = []
    for m in meshes:
        name = m["file"]
        url = link(name)
        if not name.endswith(".stl") or not url:
            raise ValueError(f"Missing STL in {report.parent}")
        key = "segment" if single else Path(name).stem.rsplit("_", 1)[-1]
        entry = {"key": key, "url": url, "size": m["extents_mm"], "faces": m["faces"]}
        if interactive:
            from mesh_preview import pack

            print(f"Building 3D preview of {name}", flush=True)
            entry["preview"] = pack(report.parent / name, m)
        files.append(entry)
    if not files:
        raise ValueError("Empty export set")
    order = ["joined", "both", "lh", "rh", "whole"]
    files.sort(key=lambda f: order.index(f["key"]) if f["key"] in order else len(order))
    stem = Path(next((m for m in meshes if m["file"].endswith("_both.stl")), meshes[0])["file"]).stem
    views = {"渲染": link(stem + "_oblique.png"), "特写": link(stem + "_macro.png"),
             "顶视": link(stem + "_dorsal.png"), "侧视": link(stem + "_side.png"),
             "三视图": link(stem + "_preview.png" if single else "printable_preview.png")}
    kind = "分割图" if single or "_mask_" in stem else "皮层曲面"
    return {"species": data["species"], "source": data.get("atlas", "自定义输入"), "kind": kind,
            "scale": data["scale"], "files": files, "blend": link(stem + ".blend"),
            "views": {k: v for k, v in views.items() if v}}


def build(inputs, output, interactive=False):
    if output.suffix.lower() != ".html":
        raise ValueError("Choose an .html file for the catalog")
    reports = []
    for path in inputs:
        found = [path] if path.is_file() else sorted(
            p for p in path.glob("*_stats.json") if not p.name.startswith("."))
        if not found:
            raise ValueError(f"No export reports found at {path}")
        reports.extend(found)
    sets = [read_set(p, output, interactive) for p in dict.fromkeys(reports)]
    payload = json.dumps(sets, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    templates = Path(__file__).parent / "templates"
    template = (templates / "catalog.html").read_text(encoding="utf-8")
    viewer = (templates / "viewer.js").read_text(encoding="utf-8") if interactive else ""
    template = template.replace("/*VIEWER*/", viewer)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(template.replace("<!--MODELS-->", payload), encoding="utf-8")
    return len(sets)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path, help="one or more export directories or stats files")
    parser.add_argument("--out", type=Path, default=Path("work/catalog.html"))
    parser.add_argument("--interactive", action="store_true",
                        help="embed smaller, rotatable previews of every listed STL")
    args = parser.parse_args()
    try:
        count = build(args.inputs, args.out, args.interactive)
    except (OSError, KeyError, ValueError) as exc:
        parser.error(str(exc))
    print(f"Linked {count} export sets in {args.out}")
