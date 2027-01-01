"""Unit tests for contact sheet PNG generation."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from visual_qa.contact_sheet import build_contact_sheet


class TestContactSheet(unittest.TestCase):
    def test_empty_records_returns_none(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "contact-sheet.png"
            self.assertIsNone(build_contact_sheet([], out))
            self.assertFalse(out.exists())

    def test_single_shot_layout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "one.png"
            Image.new("RGB", (1440, 900), (240, 244, 248)).save(src, "PNG")
            out = Path(tmp) / "contact-sheet.png"
            built = build_contact_sheet(
                [("1440x900", src)],
                out,
                status_by_label={"1440x900": (0, 0)},
            )
            self.assertEqual(built, out)
            with Image.open(out) as sheet:
                self.assertEqual(sheet.format, "PNG")
                self.assertEqual(sheet.width, 720 + 2 * 16)

    def test_four_shots_build_2x2_grid_with_height_cap(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sizes = [(1920, 1080), (1440, 900), (1280, 720), (780, 1688)]
            labels = ["1920x1080", "1440x900", "1280x720", "390x844 (Mobile)"]
            records = []
            for label, size in zip(labels, sizes):
                shot = Path(tmp) / f"{label.replace(' ', '_')}.png"
                Image.new("RGB", size, (30, 41, 59)).save(shot, "PNG")
                records.append((label, shot))

            out = Path(tmp) / "contact-sheet.png"
            built = build_contact_sheet(
                records,
                out,
                status_by_label={
                    "1920x1080": (0, 0),
                    "1440x900": (0, 1),
                    "1280x720": (1, 0),
                    "390x844 (Mobile)": (2, 1),
                },
            )
            self.assertTrue(built and built.is_file())
            with Image.open(out) as sheet:
                # 2 columns of 720px + 3 * 16px padding
                self.assertEqual(sheet.width, 2 * 720 + 3 * 16)
                # Row 1 max height = 450 (from 1440x900 scaled to 720w), Row 2 max = 560 (mobile capped)
                expected_h = (450 + 34) + (560 + 34) + 3 * 16
                self.assertEqual(sheet.height, expected_h)


if __name__ == "__main__":
    unittest.main()
