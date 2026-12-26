"""Run precon_all in a dedicated directory. Only complete reconstructions are cached."""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
from pathlib import Path
from tempfile import mkdtemp

import nibabel as nib
import numpy as np
from mesh_core import mm_affine

ROOT = Path(__file__).resolve().parents[1]
PIPELINE = ROOT / "repos" / "precon_all"
CACHE = ROOT / "work" / "recon"
FS_MOUNT = "/opt/freesurfer-6.0.0/license.txt"
MASKS = ("brain_mask", "left_hem", "right_hem", "sub_cort", "non_cort")
REQUIRED = ("surf/lh.pial", "surf/rh.pial", "mri/orig.mgz", "scan_brain_mask.nii.gz")


def check_inputs(scan: Path, masks: Path | None) -> list[Path]:
    if not scan.is_file() or not scan.name.endswith((".nii", ".nii.gz")):
        raise ValueError("Supply one T1 image in .nii or .nii.gz format")
    image = nib.load(scan)
    if len(image.shape) != 3 or image.header.get_xyzt_units()[0] not in ("unknown", "mm"):
        raise ValueError("precon_all expects a 3-D T1 image in millimeters")
    affine = mm_affine(image)
    voxels = np.asanyarray(image.dataobj)
    if voxels.dtype.kind not in "biuf" or not np.isfinite(voxels).all() or voxels.max() <= 0:
        raise ValueError("Expected a nonempty T1 image with finite real values")
    del voxels
    if masks is None:
        return []
    files = []
    for name in MASKS:
        path = masks / f"{name}.nii.gz"
        mask = nib.load(path)
        if mask.shape != image.shape or not np.allclose(mm_affine(mask), affine, atol=1e-4, rtol=1e-6):
            raise ValueError(f"{path.name} must match the dimensions and affine of the T1 image")
        values = np.asanyarray(mask.dataobj)
        if not np.isin(values, (0, 1)).all() or not values.any():
            raise ValueError(f"Expected a nonempty binary mask in {path.name}")
        files.append(path)
    return files


def fingerprint(scan, species, animal, image, standard, mask_files):
    """Include input content and reconstruction settings, independent of patient filenames."""
    h = hashlib.sha256()
    h.update(f"scan-v1/{species}/{animal}/{image}".encode())

    def add(label: str, path: Path):
        h.update(b"\0" + label.encode() + b"\0")
        with path.open("rb") as f:
            h.update(hashlib.file_digest(f, "sha256").digest())

    add("scan", scan)
    for path in mask_files:
        add(path.name, path)
    add("cort.annot.ctab", PIPELINE / "standards/cort.annot.ctab")
    for root in (PIPELINE / "bin", standard):
        if root is not None:
            for path in sorted(root.rglob("*")):
                rel = path.relative_to(root)
                if path.is_file() and not any(s.startswith(".") for s in rel.parts):
                    add(str(rel), path)
    return h.hexdigest()[:24]


def docker_command(folder, license_file, image, animal, standard):
    if not image or image.startswith("-"):
        raise ValueError("Invalid PRECON_IMAGE")
    command = ["docker", "run", "--rm", "--pull=never", "--platform", "linux/amd64",
               "--network", "none", "-w", "/data",
               "-v", f"{folder}:/data",
               "-v", f"{license_file}:{FS_MOUNT}:ro",
               "-v", f"{PIPELINE / 'bin'}:/pipeline/bin:ro",
               "-v", f"{PIPELINE / 'standards/cort.annot.ctab'}:/pipeline/standards/cort.annot.ctab:ro"]
    if standard is not None:
        command.extend(["-v", f"{standard}:/pipeline/standards/{animal}:ro"])
    command.extend(["-e", f"FS_LICENSE={FS_MOUNT}", "-e", "PCP_PATH=/pipeline",
                    "--entrypoint", "bash", image, "-lc",
                    'exec /pipeline/bin/surfing_safari.sh "$@"', "catsurfer",
                    "-i", "scan.nii.gz", "-r", "precon_all", "-a", animal])
    if standard is not None:
        command.append("-n")
    return command


def output_digest(subject):
    """Reject truncated or changed cached inputs before using a pair of surfaces."""
    digest = hashlib.sha256()
    for filename in REQUIRED:
        path = subject / filename
        if not path.is_file() or not path.stat().st_size:
            return None
        with path.open("rb") as stream:
            digest.update(hashlib.file_digest(stream, "sha256").digest())
    return digest.hexdigest()


def reconstruct(scan: Path, species: str, animal: str, standard: Path | None,
                masks: Path | None, force: bool) -> Path:
    inputs = check_inputs(scan, masks)
    if not (PIPELINE / "bin/surfing_safari.sh").is_file():
        raise ValueError("Missing precon_all. Run scripts/download_data.sh")
    if standard and not (standard / f"{animal}_brain.nii.gz").is_file():
        raise ValueError(f"Missing {animal} brain template in {standard}")
    image = os.environ.get("PRECON_IMAGE", "precon_all:local")
    key = fingerprint(scan, species, animal, image, standard, inputs)
    cache = CACHE / key
    cache.mkdir(parents=True, exist_ok=True)
    if not force:
        for marker in sorted(cache.glob("run-*/complete"), key=lambda p: p.stat().st_mtime, reverse=True):
            subject = marker.parent / "scan"
            if marker.read_text().strip() == output_digest(subject):
                print(f"Reusing {subject} (use --force for a fresh reconstruction)")
                return subject

    license_file = Path(os.environ.get("FS_LICENSE_FILE", ROOT / "license.txt")).expanduser().resolve()
    if not license_file.is_file() or not license_file.stat().st_size:
        raise ValueError("Set FS_LICENSE_FILE to a valid FreeSurfer license")
    folder = Path(mkdtemp(prefix="run-", dir=cache))
    dest = folder / "scan.nii.gz"
    if scan.name.endswith(".nii.gz"):
        shutil.copyfile(scan, dest)
    else:
        nib.save(nib.load(scan), dest)
    if inputs:
        (folder / "masks").mkdir()
        for path in inputs:
            shutil.copyfile(path, folder / "masks" / path.name)
    log = folder / "precon.log"
    print(f"Starting precon_all for {species}. Log in {log}", flush=True)
    with log.open("wb") as output:
        proc = subprocess.run(docker_command(folder, license_file, image, animal, standard),
                              stdout=output, stderr=subprocess.STDOUT, check=False)
    subject = folder / "scan"
    digest = output_digest(subject)
    if proc.returncode or not digest:
        raise ValueError(f"Reconstruction failed or incomplete (exit {proc.returncode}). "
                         f"See {log} and check the local image, license and masks")
    (folder / "complete").write_text(digest + "\n")
    return subject
