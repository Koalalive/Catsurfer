"""Derive specimen-space inputs for the Johnson v2 canine T1 example only."""
from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import nibabel as nib
import numpy as np
from atlases import CANINE_RELEASE, canine_archive
from prepare_catlas_standard import largest_component
from scipy import ndimage as ndi


def canine_masks(tissue, cortex, labels):
    """The indices below are specific to the checksummed 124 × 120 × 200 release."""
    brain = largest_component(ndi.binary_fill_holes(tissue > 0))
    i, j, k = np.ogrid[:124, :120, :200]
    # Exclude colliculi, cerebellum, and olfactory bulbs using the atlas key.
    # The brainstem has no separate label. Approximate it caudally, away
    # from labelled cortex. Protect the original cortical ribbon throughout.
    exclusion = np.isin(labels, [221, 222, 223, 224, 231, 232, 233, 234]) & ~cortex
    stem = (k < 74) & (j < 55) & (np.abs(i - 60.5) < 19) & ~ndi.binary_dilation(cortex, iterations=3)
    non_cort = brain & ~cortex & ndi.binary_dilation(exclusion | stem)
    # The medial fill should include deep tissue and ventricles but stay
    # inside the outer boundary and clear of the labelled cortical ribbon.
    internal = ndi.binary_erosion(brain, iterations=3)
    core = internal & ~non_cort & ~ndi.binary_dilation(cortex, iterations=2)
    sub_cort = largest_component(ndi.binary_opening(core))
    left = brain & (i < 61)
    return {"brain_mask": brain, "left_hem": left, "right_hem": brain & ~left,
            "sub_cort": sub_cort, "non_cort": non_cort}


def prepare_canine(source: Path | None, download: bool, out: Path) -> tuple[Path, Path]:
    archive = canine_archive(source, download)
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as tmp, ZipFile(archive) as z:
        def read(name):
            path = Path(tmp) / (Path(name).name + ".nii.gz")
            path.write_bytes(z.read(f"{CANINE_RELEASE}/{name}.nii.gz"))
            return nib.load(path)

        image = read("Canine_population_template")
        tissue = read("TSMs/Canine_population_template_TSM")
        cortex = read("whole_atlas_cortical")
        labels = read("whole_atlas_cortical_subcortical")
        for item in (image, tissue, cortex, labels):
            if item.shape != (124, 120, 200) or not np.allclose(item.affine, image.affine):
                raise ValueError("Expected the common grid of the canine atlas v2")
        masks = canine_masks(tissue.get_fdata(dtype=np.float32), cortex.get_fdata(dtype=np.float32) > 0,
                             labels.get_fdata(dtype=np.float32))
        # In this template, background is -1. Shift the intensity origin
        # before passing the image to the positive-intensity segmentation.
        t1 = np.where(masks["brain_mask"], np.maximum(0, image.get_fdata(dtype=np.float32) + 1) * 100, 0)

        def save(path, data):
            result = nib.Nifti1Image(data, image.affine, image.header.copy())
            result.set_data_dtype(data.dtype)
            nib.save(result, path)

        output = out / "canine.nii.gz"
        folder = out / "masks"
        folder.mkdir(exist_ok=True)
        save(output, t1)
        for name, mask in masks.items():
            save(folder / f"{name}.nii.gz", mask.astype(np.uint8))
    return output, folder
