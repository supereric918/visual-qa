"""Unit tests for viewport parsing, finding aggregation, and optical logo balance."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from visual_qa.inspector import (
    DEFAULT_VIEWPORTS,
    aggregate_viewport_findings,
    detect_dual_logo_mismatch,
    optical_active_height,
    parse_viewports,
)
from visual_qa.models import Viewport


class TestInspector(unittest.TestCase):
    def test_parse_viewports_default(self) -> None:
        vps = parse_viewports(DEFAULT_VIEWPORTS)
        self.assertEqual([vp.label for vp in vps], ["1920x1080", "1440x900", "1280x720", "390x844"])
        self.assertFalse(vps[0].is_mobile)
        self.assertEqual(vps[0].device_scale_factor, 1.0)
        self.assertTrue(vps[3].is_mobile)
        self.assertEqual(vps[3].device_scale_factor, 2.0)

    def test_parse_viewports_invalid(self) -> None:
        with self.assertRaises(ValueError):
            parse_viewports("not-a-size")
        with self.assertRaises(ValueError):
            parse_viewports("1440x900,80x60")
        with self.assertRaises(ValueError):
            parse_viewports(", ,")

    def test_aggregate_clean_metrics(self) -> None:
        vp = Viewport(1440, 900)
        metrics = {
            "vw": 1440,
            "vh": 900,
            "scrollW": 1440,
            "overflow": False,
            "overflowEls": [],
            "brokenImages": [],
            "ghostCheckmarks": [],
            "tinyTexts": [],
            "orphanCjk": [],
            "borderClashes": [],
            "stickyTotalH": 270,
            "stickyRatio": 0.30,
        }
        p0, p1 = aggregate_viewport_findings(vp, metrics, [])
        self.assertEqual(p0, [])
        self.assertEqual(p1, [])

    def test_aggregate_all_p0_and_p1_findings(self) -> None:
        vp = Viewport(390, 844)
        metrics = {
            "vw": 390,
            "vh": 844,
            "scrollW": 480,
            "overflow": True,
            "overflowEls": [{"selector": "section.pricing", "right": 480, "vw": 390}],
            "brokenImages": [{"src": "missing.png", "alt": "hero", "w": 200, "h": 100}],
            "ghostCheckmarks": [{"text": "Terms", "svgSize": "12x12"}],
            "tinyTexts": [{"fontSize": 8.5, "sample": "fine print"}],
            "orphanCjk": [{"text": "让前端上线更安心", "orphan": "心"}],
            "borderClashes": [
                {"selector": "div.card", "kind": "rounded-asymmetric-top", "detail": "rad=14px bt=4px bl=1px"}
            ],
            "stickyTotalH": 278,
            "stickyRatio": 0.33,
        }
        p0, p1 = aggregate_viewport_findings(vp, metrics, ["console.error: boom"])
        self.assertEqual(
            [f.check for f in p0],
            ["js_errors", "broken_images", "horizontal_overflow", "ghost_checkmarks"],
        )
        self.assertEqual(
            [f.check for f in p1],
            ["tiny_text", "orphan_cjk_lines", "border_overlap_clash", "sticky_viewport_bloat"],
        )

    def test_optical_active_height_and_dual_logo_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            shot = Path(tmp) / "desktop.png"
            img = Image.new("RGBA", (600, 120), (255, 255, 255, 255))
            draw = ImageDraw.Draw(img)
            # Tall logo: 40px tall foreground
            draw.rectangle([20, 20, 120, 59], fill=(20, 40, 200, 255))
            # Short logo: 16px tall foreground (ratio = 40/16 = 2.5x)
            draw.rectangle([160, 32, 240, 47], fill=(15, 23, 42, 255))
            # Balanced twin for second check
            draw.rectangle([320, 20, 420, 59], fill=(15, 23, 42, 255))
            img.save(shot, "PNG")

            h_tall = optical_active_height(img, {"x": 16, "y": 16, "w": 110, "h": 48})
            h_short = optical_active_height(img, {"x": 156, "y": 24, "w": 90, "h": 32})
            self.assertEqual(h_tall, 40)
            self.assertEqual(h_short, 16)

            unbalanced = detect_dual_logo_mismatch(
                shot,
                [
                    {"src": "logo-a.svg", "alt": "A", "x": 16, "y": 16, "w": 110, "h": 48},
                    {"src": "logo-b.svg", "alt": "B", "x": 156, "y": 24, "w": 90, "h": 32},
                ],
            )
            self.assertEqual(len(unbalanced), 1)
            self.assertIn("2.50x", unbalanced[0])

            balanced = detect_dual_logo_mismatch(
                shot,
                [
                    {"src": "logo-a.svg", "alt": "A", "x": 16, "y": 16, "w": 110, "h": 48},
                    {"src": "logo-c.svg", "alt": "C", "x": 316, "y": 16, "w": 110, "h": 48},
                ],
            )
            self.assertEqual(balanced, [])

            # Tiny logo box returns 0 safely
            self.assertEqual(optical_active_height(img, {"x": 0, "y": 0, "w": 2, "h": 2}), 0)


if __name__ == "__main__":
    unittest.main()
