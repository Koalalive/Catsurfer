#!/usr/bin/env python3
"""Convert a local DICOM study to NIfTI. Header cleanup does not remove identifying pixels."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

import nibabel as nib
import pydicom
import SimpleITK as sitk


def clean(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_")[:60] or "series"


def strip_metadata(source: Path, dest: Path):
    """Write new headers while retaining stored intensities, scaling and geometry."""
    img = nib.load(source)
    header = img.header.copy()
    header.extensions.clear()
    for key in ("descrip", "aux_file", "intent_name", "db_name", "data_type"):
        header[key] = b""
    result = nib.Nifti1Image(img.dataobj.get_unscaled(), img.affine, header)
    result.header.set_slope_inter(img.dataobj.slope, img.dataobj.inter)
    nib.save(result, dest)


def convert(source: Path, out: Path, anonymize: bool):
    if not source.is_dir():
        raise ValueError("Expected a DICOM directory")
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError("Choose a new or empty output directory to avoid mixing studies")
    ids = sorted(sitk.ImageSeriesReader.GetGDCMSeriesIDs(str(source)) or [])
    if not ids:
        raise ValueError("No DICOM series found in this directory")
    out.mkdir(parents=True, exist_ok=True)
    manifest = []
    with TemporaryDirectory(dir=out) as tmp:
        stage = Path(tmp)
        for index, sid in enumerate(ids, 1):
            reader = sitk.ImageSeriesReader()
            files = reader.GetGDCMSeriesFileNames(str(source), sid)
            if not files:
                raise ValueError(f"No readable files for series {index}")
            reader.SetFileNames(files)
            image = reader.Execute()
            name = f"series_{index:04d}"
            row = {"n_files": len(files), "size": list(image.GetSize()),
                   "spacing": [round(float(x), 6) for x in image.GetSpacing()]}
            if not anonymize:
                ds = pydicom.dcmread(files[0], stop_before_pixels=True, force=True)
                number = str(getattr(ds, "SeriesNumber", "x"))
                description = str(getattr(ds, "SeriesDescription", "series"))
                name += f"_{clean(number)}_{clean(description)}"
                row.update(series_uid=sid, series_number=number, series_description=description)
            row["file"] = name + ".nii.gz"
            dest = stage / row["file"]
            if anonymize:
                raw = stage / "original.nii.gz"
                sitk.WriteImage(image, str(raw))
                strip_metadata(raw, dest)
            else:
                sitk.WriteImage(image, str(dest))
            manifest.append(row)
        summary = stage / "manifest.json"
        summary.write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n")
        for row in manifest:
            (stage / row["file"]).replace(out / row["file"])
        summary.replace(out / summary.name)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dicom_dir", type=Path)
    parser.add_argument("out_dir", type=Path)
    parser.add_argument("--anonymize", action="store_true",
                        help="omit IDs and descriptions, clear NIfTI text and extensions. Review pixels separately")
    args = parser.parse_args()
    try:
        manifest = convert(args.dicom_dir, args.out_dir, args.anonymize)
    except (ValueError, OSError, RuntimeError) as exc:
        parser.error(str(exc))
    print(f"Converted {len(manifest)} series")


if __name__ == "__main__":
    main()
