import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import nibabel as nib
import numpy as np
from pydicom.dataset import FileDataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, MRImageStorage, generate_uid

from scripts.dicom_to_nii import convert, strip_metadata


class ConversionTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name)
        self.src = self.base / "dicom"
        self.src.mkdir()
        self.out = self.base / "out"

    def sample_study(self):
        study = generate_uid()
        ids = [generate_uid(), generate_uid()]
        for series, uid in enumerate(ids):
            for index in range(3):
                meta = FileMetaDataset()
                meta.MediaStorageSOPClassUID = MRImageStorage
                meta.MediaStorageSOPInstanceUID = generate_uid()
                meta.TransferSyntaxUID = ExplicitVRLittleEndian
                path = self.src / f"SYNTHETIC_{series}_{index}.dcm"
                ds = FileDataset(str(path), {}, file_meta=meta, preamble=bytes(128))
                ds.SOPClassUID, ds.SOPInstanceUID = MRImageStorage, meta.MediaStorageSOPInstanceUID
                ds.Modality = "MR"
                ds.PatientName = "PRIVATE^SYNTHETIC"
                ds.PatientID = "TESTID123"
                ds.StudyInstanceUID, ds.SeriesInstanceUID = study, uid
                ds.SeriesNumber = 82
                ds.SeriesDescription = "DO_NOT_RETAIN"
                ds.InstanceNumber = index + 1
                ds.Rows, ds.Columns = 8, 9
                ds.ImagePositionPatient = [0, 0, 2 * index]
                ds.ImageOrientationPatient = [1, 0, 0, 0, 1, 0]
                ds.PixelSpacing = [1.5, 1]
                ds.SliceThickness = 2
                ds.SamplesPerPixel = 1
                ds.PhotometricInterpretation = "MONOCHROME2"
                ds.BitsAllocated, ds.BitsStored = 16, 16
                ds.HighBit, ds.PixelRepresentation = 15, 0
                ds.PixelData = np.full((8, 9), series * 100 + index, dtype="<u2").tobytes()
                ds.save_as(path)
        return [study, *ids]

    def test_anonymous_manifest_names_headers_and_voxels(self):
        ids = self.sample_study()
        entries = convert(self.src, self.out, True)
        self.assertEqual(len(entries), 2)
        manifest = (self.out / "manifest.json").read_text()
        for text in ["DO_NOT_RETAIN", "PRIVATE", "TESTID123", "SYNTHETIC", "series_number", *ids]:
            self.assertNotIn(text, manifest)
        mins = []
        for i, row in enumerate(entries, 1):
            self.assertEqual(row["file"], f"series_{i:04d}.nii.gz")
            self.assertEqual(set(row), {"file", "n_files", "size", "spacing"})
            img = nib.load(self.out / row["file"])
            self.assertEqual(img.shape, (9, 8, 3))
            self.assertFalse(img.header.extensions)
            np.testing.assert_allclose(img.header.get_zooms(), [1, 1.5, 2])
            self.assertEqual(img.header["descrip"].item(), b"")
            mins.append(img.get_fdata().min())
            self.assertEqual(np.ptp(img.get_fdata()), 2)
        self.assertEqual(sorted(mins), [0, 100])

    def test_descriptions_do_not_collide_and_no_overwrite(self):
        self.sample_study()
        entries = convert(self.src, self.out, False)
        self.assertEqual(len({row["file"] for row in entries}), 2)
        self.assertIn("series_uid", entries[0])
        with self.assertRaisesRegex(ValueError, "empty output"):
            convert(self.src, self.out, True)

    def test_nifti_scaling_and_geometry_survive_cleanup(self):
        a, b = self.base / "in.nii.gz", self.base / "out.nii.gz"
        img = nib.Nifti1Image(np.arange(24, dtype=np.int16).reshape(2, 3, 4),
                              np.diag([1., 2., -3., 1.]))
        img.header["aux_file"] = b"private"
        img.header.extensions.append(nib.nifti1.Nifti1Extension(6, b"private"))
        img.header.set_slope_inter(0.73, -22)
        nib.save(img, a)
        strip_metadata(a, b)
        before, after = nib.load(a), nib.load(b)
        np.testing.assert_array_equal(before.get_fdata(), after.get_fdata())
        np.testing.assert_array_equal(before.affine, after.affine)
        self.assertEqual(before.get_data_dtype(), after.get_data_dtype())
        self.assertFalse(after.header.extensions)
        self.assertEqual(after.header["aux_file"].item(), b"")

    def test_missing_series_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "No DICOM series"):
            convert(self.src, self.out, True)
        self.assertFalse(self.out.exists())
