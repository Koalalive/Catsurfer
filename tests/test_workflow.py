import argparse
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import nibabel as nib
import numpy as np

from tests import ROOT

# isort: split
import reconstruct
import workflow
from atlases import PRESETS, download, resolve_inputs


class WorkflowTests(TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.pipeline = self.root / "precon"
        self.standard = self.pipeline / "standards/dog"
        self.standard.mkdir(parents=True)
        (self.standard / "dog_brain.nii.gz").write_bytes(b"template")
        (self.pipeline / "standards/cort.annot.ctab").write_bytes(b"labels")
        (self.pipeline / "bin").mkdir()
        (self.pipeline / "bin/surfing_safari.sh").write_text("example")
        self.masks = self.root / "masks"
        self.masks.mkdir()
        self.t1 = self.root / "case one; spaces in scan.nii"
        self.license = self.root / "test-license"
        self.license.write_text("testing")
        with_input = nib.Nifti1Image(np.ones((6, 6, 6), np.uint8), np.eye(4))
        nib.save(with_input, self.t1)
        for name in reconstruct.MASKS:
            nib.save(with_input, self.masks / f"{name}.nii.gz")
        self.enterContext(patch.object(reconstruct, "PIPELINE", self.pipeline))
        self.enterContext(patch.object(reconstruct, "CACHE", self.root / "work"))
        self.enterContext(patch.dict(os.environ, FS_LICENSE_FILE=str(self.license), PRECON_IMAGE="example:local"))
        self.calls = []

    def fake_docker(self, cmd, **kwargs):
        self.calls.append(cmd)
        folder = Path(cmd[cmd.index("-v") + 1].removesuffix(":/data"))
        self.assertTrue(folder.is_dir())
        self.assertEqual(nib.load(folder / "scan.nii.gz").shape, (6, 6, 6))
        for name in reconstruct.REQUIRED:
            path = folder / "scan" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"nonempty")
        return subprocess.CompletedProcess(cmd, 0)

    def run_standard(self, force=False):
        return reconstruct.reconstruct(self.t1, "dog", "dog", self.standard, None, force)

    def test_native_masks_are_scoped_and_filename_is_never_shell_code(self):
        (self.masks / "private.dcm").write_bytes(b"irrelevant")
        with patch("reconstruct.subprocess.run", self.fake_docker):
            folder = reconstruct.reconstruct(self.t1, "dog", "masks", None, self.masks, False)
        cmd = self.calls[0]
        self.assertNotIn(self.t1.name, " ".join(cmd))
        self.assertEqual(cmd[cmd.index("--network") + 1], "none")
        self.assertIn("--pull=never", cmd)
        self.assertIn(f"{self.license.resolve()}:{reconstruct.FS_MOUNT}:ro", cmd)
        self.assertNotIn("-n", cmd)
        self.assertEqual(cmd[-2:], ["-a", "masks"])
        self.assertNotIn(f"{ROOT}:/data", cmd)
        self.assertFalse((folder.parent / "masks/private.dcm").exists())
        self.assertEqual(len([p for p in (folder.parent / "masks").iterdir()
                              if not p.name.startswith(".")]), 5)

    def test_cache_tied_to_inputs_pipeline_and_verified_outputs(self):
        with patch("reconstruct.subprocess.run", self.fake_docker):
            first = self.run_standard()
            self.assertIn("-n", self.calls[0])
            self.license.unlink()
            try:
                self.assertEqual(first, self.run_standard())
            finally:
                self.license.write_text("test")
            (first / "surf/rh.pial").write_bytes(b"truncated")
            repaired = self.run_standard()
            self.assertNotEqual(first, repaired)
            self.assertEqual(repaired, self.run_standard())
            img = nib.Nifti1Image(np.full((6, 6, 6), 2, np.uint8), np.eye(4))
            nib.save(img, self.t1)
            changed = self.run_standard()
            self.assertNotEqual(repaired.parent.parent, changed.parent.parent)
            (self.standard / "dog_brain.nii.gz").write_bytes(b"different template")
            template = self.run_standard()
            self.assertNotEqual(changed.parent.parent, template.parent.parent)
            (self.pipeline / "bin/surfing_safari.sh").write_text("a different version")
            self.assertNotEqual(template.parent.parent, self.run_standard().parent.parent)
            self.assertEqual(len(self.calls), 5)

    def test_failed_force_or_missing_output_preserves_success_and_user_input(self):
        with patch("reconstruct.subprocess.run", self.fake_docker):
            good = self.run_standard()
        for code in (1, 0):
            result = subprocess.CompletedProcess([], code)
            with patch("reconstruct.subprocess.run", return_value=result):
                with self.assertRaisesRegex(ValueError, "failed or incomplete"):
                    self.run_standard(force=True)
                self.assertEqual(good, self.run_standard())
        self.assertTrue(self.t1.is_file())
        self.assertTrue((good / "surf/lh.pial").is_file())

    def test_misaligned_native_masks_rejected_before_docker(self):
        misaligned = nib.Nifti1Image(np.ones((6, 6, 6), np.uint8), np.diag([-1, 1, 1, 1]))
        nib.save(misaligned, self.masks / "left_hem.nii.gz")
        with self.assertRaisesRegex(ValueError, "affine"), patch("reconstruct.subprocess.run") as docker:
            reconstruct.reconstruct(self.t1, "rabbit", "masks", None, self.masks, False)
        docker.assert_not_called()

    def test_missing_atlas_never_falls_back_to_cat(self):
        proc = subprocess.run([ROOT / "run_workflow.sh", "subject", self.t1, "--species", "rabbit"],
                              cwd=self.root, capture_output=True, text=True, check=False)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("No automatic T1 template", proc.stderr)

    def test_example_shape_and_checksum_guard(self):
        with self.assertRaisesRegex(ValueError, "dimensions"):
            resolve_inputs("rat", self.t1, False)
        folder = self.root / "atlas"

        def bad_download(cmd, **kwargs):
            Path(cmd[cmd.index("--output") + 1]).write_bytes(b"not the atlas")

        with patch("atlases.subprocess.run", bad_download), self.assertRaisesRegex(ValueError, "Unexpected"):
            download(PRESETS["mouse"], folder)
        self.assertFalse((folder / PRESETS["mouse"].files[0]).exists())

    def test_rabbit_pair_labels_are_disjoint_and_correctly_ordered(self):
        args = argparse.Namespace(species="rabbit", atlas=self.root, download=False, preserve_folds=False)
        with patch("workflow.resolve_inputs", return_value=(PRESETS["rabbit"], [self.t1])), \
                patch("workflow.export_printable.run", return_value={}) as export:
            workflow.run_atlas(args)
            export.assert_called_once_with(args)
        self.assertEqual(args.left_mask, args.right_mask)
        self.assertEqual(args.left_labels, tuple(range(2, 21, 2)))
        self.assertEqual(args.right_labels, tuple(range(1, 20, 2)))

    def test_masks_with_different_contents_change_cache_key(self):
        with patch("reconstruct.subprocess.run", self.fake_docker):
            def native():
                return reconstruct.reconstruct(self.t1, "dog", "masks", None, self.masks, False)
            prior = native()
            data = np.zeros((6, 6, 6), np.uint8)
            data[:3] = 1
            nib.save(nib.Nifti1Image(data, np.eye(4)), self.masks / "left_hem.nii.gz")
            self.assertNotEqual(prior.parent.parent, native().parent.parent)
