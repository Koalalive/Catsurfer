"""Versioned example inputs. These label IDs only apply to the named atlas releases."""
from __future__ import annotations

import hashlib
import subprocess
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import nibabel as nib

CANINE_RELEASE = "Johnson_etal_2019_Canine_Atlas_v2"
DATA_ROOT = Path(__file__).resolve().parents[1] / "data"


@dataclass(frozen=True)
class Atlas:
    name: str
    files: tuple[str, ...]
    shape: tuple[int, int, int]
    # Calibrated on these label volumes only, at 192 samples across the model.
    sigma: float
    level: float
    labels: tuple[int, ...] | None = None
    right_labels: tuple[int, ...] | None = None
    url: str | None = None
    checksum: str | None = None


PRESETS = {
    "dog": Atlas(
        "Johnson et al. canine atlas v2",
        ("left_hemisphere_cortical.nii.gz", "right_hemisphere_cortical.nii.gz"), (61, 120, 200),
        sigma=5.0, level=0.48,
        url="https://ecommons.cornell.edu/server/api/core/bitstreams/dd1636eb-b542-4cf8-9789-cbd7b7cd0ea5/content",
        checksum="798519889488c98dc70e54688e9ca6bba7676ca5ece8d6964d6811f6186ab41b",
    ),
    "rabbit": Atlas(
        "RBT 1.0 LRAtlas", ("tpl-RBTV1_res-015_desc-LRAtlas_dseg.nii.gz",), (291, 264, 386),
        sigma=3.75, level=0.48,
        labels=tuple(range(2, 21, 2)), right_labels=tuple(range(1, 20, 2)),
    ),
    "mouse": Atlas(
        "MouseIn CCFv3 seg-v1", ("tpl-MouseIn_atlas-CCFv3_seg-v1_res-1_dseg.nii.gz",), (108, 108, 64),
        sigma=3.25, level=0.48,
        labels=(3, 10, 16, 21, 22, 27, 28, 36, 40, 43, 45, 48, 49, 51, 52, 57, 58, 59, 69),
        url="https://templateflow.s3.amazonaws.com/tpl-MouseIn/tpl-MouseIn_atlas-CCFv3_seg-v1_res-1_dseg.nii.gz",
        checksum="dc91fed2a040ec09a7d39f7714d248eca46d7f212c562d24b4be6bd193230567",
    ),
    "rat": Atlas(
        "WHS Osen2019", ("tpl-WHS_atlas-Osen2019_res-1_dseg.nii.gz",), (512, 1024, 512),
        sigma=2.15, level=0.53,
        labels=(10, 77, 92, 108, 112, 113, 114, 115, 151, 152, 153),
        url="https://templateflow.s3.amazonaws.com/tpl-WHS/tpl-WHS_atlas-Osen2019_res-1_dseg.nii.gz",
        checksum="515dd7858b2a9f8fbf2aa5c329ca9dde7df640e26847bf745ec756b4e13fb7ac",
    ),
}


def check_release(atlas: Atlas, source: Path):
    with source.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != atlas.checksum:
            raise ValueError(f"Unexpected download for {atlas.name}. Check the dataset version")


def download(atlas: Atlas, folder: Path):
    if not atlas.url:
        raise ValueError("Obtain RBT 1.0 from https://doi.org/10.57760/sciencedb.35665 and pass --atlas")
    folder.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder) as tmp:
        source = Path(tmp) / "download"
        subprocess.run(["curl", "--http1.1", "--fail", "--show-error", "--location", "--proto", "=https",
                        "--retry", "2", "--max-time", "600", "--output", str(source), atlas.url],
                       check=True)
        check_release(atlas, source)
        if len(atlas.files) == 1:
            source.replace(folder / atlas.files[0])
        else:
            with ZipFile(source) as z:
                for filename in atlas.files:
                    # Only read the two known cortical images. Ignore all other archive entries.
                    entry = f"{CANINE_RELEASE}/Hemispheres/{filename}"
                    (Path(tmp) / filename).write_bytes(z.read(entry))
            for filename in atlas.files:
                if not (folder / filename).exists():
                    (Path(tmp) / filename).replace(folder / filename)
            source.replace(folder / f"{CANINE_RELEASE}.zip")


def canine_archive(source: Path | None, allow_download: bool) -> Path:
    if source and allow_download:
        raise ValueError("Choose either --atlas or --download")
    atlas = PRESETS["dog"]
    path = source or DATA_ROOT / "dog" / f"{CANINE_RELEASE}.zip"
    if allow_download and not path.exists():
        download(atlas, path.parent)
    if not path.is_file():
        raise ValueError("Canine T1 requires the original atlas v2 ZIP. Use --download or --atlas FILE.zip")
    check_release(atlas, path)
    return path


def resolve_inputs(species: str, source: Path | None, allow_download: bool):
    atlas = PRESETS[species]
    folder = DATA_ROOT / species
    if source is not None:
        if allow_download:
            raise ValueError("Choose either --atlas or --download")
        folder = source
    if folder.is_file() and len(atlas.files) == 1:
        paths = [folder]
    else:
        paths = [folder / f for f in atlas.files]
    if allow_download and not any(p.exists() for p in paths):
        download(atlas, folder)
    for p in paths:
        if not p.is_file():
            raise ValueError(f"Expected {atlas.name}: {p}. See README for --atlas and --download")
        if nib.load(p).shape != atlas.shape:
            raise ValueError(f"Expected {atlas.name} dimensions {atlas.shape}. For other data use mask or surfaces")
    return atlas, paths
