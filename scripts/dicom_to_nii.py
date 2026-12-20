#!/usr/bin/env python3
"""Convert DICOM series in a directory to per-series NIfTI files with SimpleITK.

Usage: dicom_to_nii.py <dicom_dir> <out_dir> [--anonymize]
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import nibabel as nib
import numpy as np
import pydicom
import SimpleITK as sitk


def clean(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_")[:60] or "series"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("dicom_dir", type=Path)
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--anonymize", action="store_true")
    args = ap.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    reader = sitk.ImageSeriesReader()
    series_ids = reader.GetGDCMSeriesIDs(str(args.dicom_dir))
    print(f"found {len(series_ids)} SimpleITK series")
    manifest = []
    for sid in series_ids:
        files = reader.GetGDCMSeriesFileNames(str(args.dicom_dir), sid)
        if not files:
            continue
        ds0 = pydicom.dcmread(files[0], stop_before_pixels=True, force=True)
        num = str(getattr(ds0, "SeriesNumber", "x"))
        desc = str(getattr(ds0, "SeriesDescription", "series"))
        datatype = str(getattr(ds0, "DataType", "orig"))
        out = args.out_dir / f"series{num}_{clean(desc)}.nii.gz"
        r = sitk.ImageSeriesReader()
        r.SetFileNames(files)
        img = r.Execute()
        sitk.WriteImage(img, str(out))
        if args.anonymize:
            ni = nib.load(str(out))
            hdr = ni.header.copy()
            hdr["descrip"] = b""
            for key in list(hdr.keys()):
                if key.lower() not in {"dim", "pixdim", "datatype", "bitpix", "vox_offset", "scl_slope", "scl_inter", "qform_code", "sform_code", "quatern_b", "quatern_c", "quatern_d", "qoffset_x", "qoffset_y", "qoffset_z", "srow_x", "srow_y", "srow_z"}:
                    try:
                        del hdr[key]
                    except Exception:
                        pass
            nib.save(nib.Nifti1Image(ni.get_fdata(dtype=np.float32), ni.affine, hdr), str(out))
        size = img.GetSize()
        spacing = img.GetSpacing()
        print(f"{out.name}: n_files={len(files)} size={size} spacing={tuple(round(x,3) for x in spacing)}")
        manifest.append({
            "file": out.name, "series_uid": sid, "series_number": num,
            "series_description": desc, "n_files": len(files),
            "size": list(size), "spacing": [round(float(x), 6) for x in spacing],
        })
    import json
    (args.out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
