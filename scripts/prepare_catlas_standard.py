#!/usr/bin/env python3
"""Build a precon_all-compatible cat standard from the public CATLAS repository.

Inputs (from https://github.com/CerebralSystemsLab/CATLAS):
  CatT1avg.nii : 0.5 mm T1-weighted population-average cat brain (brain-extracted)
  TPM.nii      : 4D tissue probability map (GM, WM, CSF, non-brain)
  CATLAS.nii   : cortical/subcortical/cerebellar label atlas (155 labels)
  CATLAS.txt   : label names

This script writes:
  <standards>/cat/extraction/{cat_temp,cat_brain,brain_mask}.nii.gz
  <standards>/cat/fill/{left_hem,right_hem,sub_cort,non_cort}.nii.gz
  <standards>/cat/seg_priors/{gm,wm,csf}.nii.gz
  <input_out>  : gzipped copy of CatT1avg for precon_all

Note: CatT1avg is already brain-extracted. The generated standard is therefore
validated for `surfing_safari.sh -n` (pre-extracted mode). For a whole-head
subject, replace cat_temp.nii.gz with a whole-head template later.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import nibabel as nib
import numpy as np
from nibabel.processing import resample_from_to
from scipy import ndimage as ndi


def save_like(img: nib.spatialimages.SpatialImage, data: np.ndarray, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    out = nib.Nifti1Image(data.astype(np.float32), img.affine, img.header.copy())
    out.set_data_dtype(np.float32)
    nib.save(out, str(path))


def largest_component(mask: np.ndarray) -> np.ndarray:
    lab, n = ndi.label(mask)
    if n == 0:
        return mask.astype(bool)
    sizes = ndi.sum(mask, lab, range(1, n + 1))
    return lab == (int(np.argmax(sizes)) + 1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--catlas-dir", type=Path, default=Path("repos/CATLAS"))
    ap.add_argument("--standards-out", type=Path, default=Path("repos/precon_all/standards/cat"))
    ap.add_argument("--input-out", type=Path, default=Path("work/run_catlas/catlas_template_T1w.nii.gz"))
    ap.add_argument("--qc-dir", type=Path, default=Path("work/qc"))
    args = ap.parse_args()

    cat = args.catlas_dir
    t1_img = nib.load(str(cat / "CatT1avg.nii"))
    t1 = t1_img.get_fdata(dtype=np.float32)
    tpm = nib.load(str(cat / "TPM.nii")).get_fdata(dtype=np.float32)
    # CATLAS distributes the TPM in voxel correspondence with CatT1avg.
    # Preserve this alignment despite a small difference in their origins.
    if t1.ndim != 3 or tpm.shape != (*t1.shape, 4):
        ap.error("Expected CatT1avg and its four-channel TPM on the same voxel grid")
    if not (np.isfinite(t1).all() and np.isfinite(tpm).all()):
        ap.error("Non-finite CATLAS image data")
    gm_p, wm_p, csf_p = tpm[..., 0], tpm[..., 1], tpm[..., 2]
    tissue = gm_p + wm_p + csf_p

    # 1. Brain mask: tissue probability > 0.5, holes filled, largest component.
    brain = largest_component(ndi.binary_fill_holes(tissue > 0.5))
    brain = ndi.binary_closing(brain, iterations=1) & (tissue > 0.2)
    brain = largest_component(ndi.binary_fill_holes(brain))

    # 2. Resample CATLAS labels to the T1 grid to get cortex / cerebellum / subcortex.
    lab_img = nib.load(str(cat / "CATLAS.nii"))
    lab = np.asarray(resample_from_to(lab_img, t1_img, order=0).dataobj).astype(np.int16)
    cortex = np.isin(lab, range(10, 156))
    subcort_nuclei = np.isin(lab, range(1, 8))
    cerebellum = np.isin(lab, [8, 9])

    # World coordinates for every voxel (used for midline split and brainstem heuristic).
    ii, jj, kk = np.meshgrid(*[np.arange(s) for s in brain.shape], indexing="ij")
    world = nib.affines.apply_affine(t1_img.affine, np.c_[ii.ravel(), jj.ravel(), kk.ravel()])
    wx = world[:, 0].reshape(brain.shape)
    wy = world[:, 1].reshape(brain.shape)
    wz = world[:, 2].reshape(brain.shape)

    # CATLAS label names put "L" at world x > 0 in this template (checked empirically).
    cortex_d = ndi.binary_dilation(cortex, iterations=1)

    # 3. Non-cortical mask: cerebellum + a conservative caudal/ventral midline
    #    brainstem heuristic (validated visually on CatT1avg; refine per subject if needed).
    brainstem = (
        brain
        & (wy < -18.0)
        & (wz < -6.0)
        & (np.abs(wx) < 8.0)
        & ~cortex_d
        & ~cerebellum
    )
    brainstem = largest_component(brainstem)
    non_cort = ndi.binary_dilation(cerebellum | brainstem, iterations=1) & brain

    # 4. Subcortical fill mask: everything inside the brain that is not cortex or non-cortex.
    #    This includes gyral WM, corpus callosum, ventricles and subcortical nuclei.
    sub_cort = brain & ~cortex_d & ~non_cort
    sub_cort = ndi.binary_opening(sub_cort, iterations=1)
    sub_cort = largest_component(sub_cort)

    # 5. Hemisphere masks.
    left_hem = brain & (wx > 0.0)
    right_hem = brain & (wx <= 0.0)
    if not all(m.any() for m in (left_hem, right_hem, cortex, sub_cort, non_cort)):
        ap.error("Empty CATLAS structures. Check the template version and label alignment")

    # Outputs.
    std = args.standards_out
    for sub in ["extraction", "fill", "seg_priors"]:
        (std / sub).mkdir(parents=True, exist_ok=True)

    save_like(t1_img, t1, std / "extraction" / "cat_temp.nii.gz")
    save_like(t1_img, t1, std / "extraction" / "cat_brain.nii.gz")
    # seg_animal.sh expects these top-level copies (same layout as the pig standard).
    save_like(t1_img, t1, std / "cat_temp.nii.gz")
    save_like(t1_img, t1, std / "cat_brain.nii.gz")
    save_like(t1_img, brain, std / "extraction" / "brain_mask.nii.gz")
    save_like(t1_img, brain, std / "extraction" / "reg_mask.nii.gz")
    save_like(t1_img, left_hem, std / "fill" / "left_hem.nii.gz")
    save_like(t1_img, right_hem, std / "fill" / "right_hem.nii.gz")
    save_like(t1_img, sub_cort, std / "fill" / "sub_cort.nii.gz")
    save_like(t1_img, non_cort, std / "fill" / "non_cort.nii.gz")
    save_like(t1_img, gm_p, std / "seg_priors" / "gm.nii.gz")
    save_like(t1_img, wm_p, std / "seg_priors" / "wm.nii.gz")
    save_like(t1_img, csf_p, std / "seg_priors" / "csf.nii.gz")

    # Input copy (gzipped NIfTI; nibabel writes .nii.gz).
    args.input_out.parent.mkdir(parents=True, exist_ok=True)
    nib.save(nib.Nifti1Image(t1, t1_img.affine), str(args.input_out))

    vox_cm3 = abs(np.linalg.det(t1_img.affine[:3, :3])) / 1000.0
    stats = {
        "t1_shape": list(t1.shape),
        "voxel_volume_cm3": float(vox_cm3),
        "brain_cm3": float(brain.sum() * vox_cm3),
        "left_hem_cm3": float(left_hem.sum() * vox_cm3),
        "right_hem_cm3": float(right_hem.sum() * vox_cm3),
        "cortex_labels_cm3": float(cortex.sum() * vox_cm3),
        "subcortical_nuclei_cm3": float(subcort_nuclei.sum() * vox_cm3),
        "cerebellum_labels_cm3": float(cerebellum.sum() * vox_cm3),
        "brainstem_heuristic_cm3": float(brainstem.sum() * vox_cm3),
        "non_cort_cm3": float(non_cort.sum() * vox_cm3),
        "sub_cort_cm3": float(sub_cort.sum() * vox_cm3),
    }
    for k, v in stats.items():
        print(f"{k}: {v}")

    # Quick QC montage.
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        args.qc_dir.mkdir(parents=True, exist_ok=True)
        fig, axs = plt.subplots(3, 3, figsize=(15, 11))
        slices = [(0, 75), (1, 95), (2, 44)]
        for row, (axis, idx) in enumerate(slices):
            for ax, (arr, title) in zip(axs[row, :2], [(t1, "T1"), (brain, "brain_mask")], strict=True):
                if axis == 0:
                    a = arr[idx, :, :].T
                elif axis == 1:
                    a = arr[:, idx, :].T
                else:
                    a = arr[:, :, idx].T
                ax.imshow(np.rot90(a), cmap="gray")
                ax.set_title(f"{title} axis={axis} idx={idx}")
                ax.axis("off")
            ax = axs[row, 2]
            if axis == 0:
                base, ncm, scm, cbm, ctx = (
                    t1[idx, :, :].T, non_cort[idx, :, :].T, sub_cort[idx, :, :].T,
                    cerebellum[idx, :, :].T, cortex[idx, :, :].T,
                )
            elif axis == 1:
                base, ncm, scm, cbm, ctx = (
                    t1[:, idx, :].T, non_cort[:, idx, :].T, sub_cort[:, idx, :].T,
                    cerebellum[:, idx, :].T, cortex[:, idx, :].T,
                )
            else:
                base, ncm, scm, cbm, ctx = (
                    t1[:, :, idx].T, non_cort[:, :, idx].T, sub_cort[:, :, idx].T,
                    cerebellum[:, :, idx].T, cortex[:, :, idx].T,
                )
            ax.imshow(np.rot90(base), cmap="gray")
            for m, c in [(ctx, "red"), (scm, "lime"), (ncm, "cyan"), (cbm, "blue")]:
                if m.max() > 0:
                    ax.contour(np.rot90(m.astype(float)), levels=[0.5], colors=[c], linewidths=0.8)
            ax.set_title("cortex(red) sub_cort(green) non_cort(cyan) cbm(blue)")
            ax.axis("off")
        fig.tight_layout()
        fig.savefig(args.qc_dir / "cat_standard_masks.png", dpi=120)
        plt.close(fig)
    except (ImportError, OSError, RuntimeError) as exc:  # pragma: no cover
        print(f"QC montage skipped: {exc}")

    (std / "readme.md").write_text(
        "# CATLAS-derived `cat` standard for precon_all\n\n"
        "Generated by `scripts/prepare_catlas_standard.py` from:\n"
        "- Stolzberg et al. 2017, J Comp Neurol, doi:10.1002/cne.24271\n"
        "- https://github.com/CerebralSystemsLab/CATLAS\n\n"
        "The template (`CatT1avg.nii`) is a brain-extracted 7 T population average, so use\n"
        "`surfing_safari.sh -n -a cat` for this sample. Masks are in CATLAS template space.\n"
        "The `non_cort` mask combines CATLAS cerebellum labels with a conservative geometric\n"
        "brainstem heuristic; review it before using this standard for quantitative morphometry.\n"
    )


if __name__ == "__main__":
    main()
