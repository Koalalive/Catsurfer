import hashlib
import io
import sys
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np

from tests import ROOT

# isort: split
import atlases
import workflow
from prepare_canine import canine_masks


class AtlasTests(unittest.TestCase):
    def test_catlas_filter_retains_its_physical_width_on_fine_grids(self):
        for options, sigma in (([], 4), (["--resolution", "256"], 4.5),
                               (["--resolution", "320"], 5.625),
                               (["--resolution", "320", "--cortex-sigma", "4"], 4),
                               (["--resolution", "320", "--no-preserve-folds"], 2.15)):
            with self.subTest(options=options), \
                    patch.object(sys, "argv", ["workflow", "demo", "--species", "cat", *options]), \
                    patch("workflow.prepare_cat", return_value=(ROOT / "template", ROOT / "scan.nii")), \
                    patch("workflow.reconstruct"), patch("workflow.export_printable.run") as export:
                workflow.main()
                args = export.call_args.args[0]
                self.assertEqual(args.cortex_sigma, sigma)
                if sigma in (4.5, 5.625):
                    self.assertEqual(args.fallback_sigma, 4 * args.resolution / 192)
                else:
                    self.assertFalse(hasattr(args, "fallback_sigma"))

    def test_pni50_orientation_is_specific_to_the_demo_and_overridable(self):
        for extra, rotation in (([], -90), (["--rotate-x", "0"], 0)):
            with patch.object(sys, "argv", ["workflow", "demo", "--species", "pig", *extra]), \
                    patch("workflow.reconstruct"), patch("workflow.export_printable.run") as export:
                workflow.main()
                args = export.call_args.args[0]
                self.assertEqual(args.atlas_name, "PNI50")
                self.assertEqual(args.rotate_x, rotation)
                self.assertEqual(args.resolution, 256)
                self.assertTrue(args.preserve_folds)
        with patch.object(sys, "argv", ["workflow", "subject", "scan.nii", "--species", "pig"]), \
                patch("workflow.reconstruct", return_value=ROOT / "cache/run/scan"), \
                patch("workflow.export_printable.run") as export:
            workflow.main()
            self.assertEqual(export.call_args.args[0].rotate_x, 0)

    def test_canine_t1_uses_its_own_masks_and_output_folder(self):
        t1, masks = Path("dog.nii.gz"), Path("masks")
        with patch.object(sys, "argv", ["workflow", "demo", "--species", "dog", "--from-t1", "--download"]), \
                patch("prepare_canine.prepare_canine", return_value=(t1, masks)), \
                patch("workflow.reconstruct") as recon, patch("workflow.export_printable.run") as export:
            workflow.main()
            recon.assert_called_once_with(t1, "dog", "masks", None, masks, False)
            args = export.call_args.args[0]
            self.assertEqual(args.out_dir.name, "demo-dog-t1")
            self.assertEqual(args.brain_mask, masks / "brain_mask.nii.gz")
            self.assertTrue(args.preserve_folds)
            self.assertIsNone(args.left_mask)

    def test_canine_masks_partition_and_protect_labelled_cortex(self):
        tissue = np.zeros((124, 120, 200), np.uint8)
        tissue[20:104, 20:100, 10:190] = 2
        labels = np.zeros_like(tissue)
        labels[44:76, 20:55, 25:42] = 223
        cortex = np.zeros_like(tissue, dtype=bool)
        cortex[30:94, 50:95, 40:170] = True
        masks = canine_masks(tissue, cortex, labels)
        self.assertFalse((masks["left_hem"] & masks["right_hem"]).any())
        np.testing.assert_array_equal(masks["left_hem"] | masks["right_hem"], masks["brain_mask"])
        self.assertTrue(masks["left_hem"][60, 60, 110])
        self.assertTrue(masks["right_hem"][61, 60, 110])
        self.assertFalse((masks["non_cort"] & masks["sub_cort"]).any())
        for key in ("non_cort", "sub_cort"):
            self.assertTrue(masks[key].any())
            self.assertFalse((masks[key] & cortex).any())
        self.assertTrue(masks["non_cort"][55, 45, 30])

    def test_dog_source_is_verified_and_cached_for_both_routes(self):
        buffer = io.BytesIO()
        atlas = atlases.PRESETS["dog"]
        with ZipFile(buffer, "w") as archive:
            for name in atlas.files:
                archive.writestr(f"{atlases.CANINE_RELEASE}/Hemispheres/{name}", name)
            archive.writestr("extra.txt", "unrelated")
        data = buffer.getvalue()
        atlas = replace(atlas, checksum=hashlib.sha256(data).hexdigest())

        def fetch(command, **kwargs):
            Path(command[command.index("--output") + 1]).write_bytes(data)

        with TemporaryDirectory() as folder, patch("atlases.DATA_ROOT", Path(folder)), \
                patch.dict(atlases.PRESETS, dog=atlas), patch("atlases.subprocess.run", side_effect=fetch) as curl:
            source = atlases.canine_archive(None, True)
            self.assertEqual(source, atlases.canine_archive(None, True))
            self.assertEqual(source, atlases.canine_archive(source, False))
            self.assertFalse((source.parent / "extra.txt").exists())
            self.assertTrue(all((source.parent / name).is_file() for name in atlas.files))
            source.write_bytes(b"truncated")
            with self.assertRaisesRegex(ValueError, "Unexpected download"):
                atlases.canine_archive(None, True)
            curl.assert_called_once()
