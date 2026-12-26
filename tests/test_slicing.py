import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

from tests import ROOT

# isort: split
import verify_exports


class SlicerTests(unittest.TestCase):
    def slice(self, heights, role="External perimeter", expected=1.0):
        def slicer(command, **kwargs):
            self.assertIn("--no-binary-gcode", command)
            folder = Path(command[command.index("--datadir") + 1])
            self.assertTrue(folder.is_dir())
            output = Path(command[command.index("--output") + 1])
            output.write_text("".join(f";Z:{z}\n;TYPE:{role}\nG1 X10 Y20 E1\n" for z in heights))
            return subprocess.CompletedProcess(command, 0)

        with patch("verify_exports.subprocess.run", side_effect=slicer):
            return verify_exports.test_slice(ROOT / "model.stl", "PrusaSlicer", expected)

    def test_complete_layers_and_top(self):
        self.assertEqual(self.slice([.2, .36, .52, .68, .84, 1.0]),
                         {"perimeter_layers": 6, "top_mm": 1.0, "perimeter_moves": 6})

    def test_reject_support_only_missing_or_reversed_layers(self):
        for levels in ([], [.52, .68, .84, 1.0], [.2, .84, 1.0], [.2, .52, .36, .68, 1.0], [.2, .36]):
            with self.subTest(heights=levels), self.assertRaisesRegex(ValueError, "incomplete"):
                self.slice(levels)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.slice([.2, .36, .52, .68, .84, 1.0], role="Support material")
