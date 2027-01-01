"""Unit tests for CLI argument handling, browser discovery, and exit codes."""

from __future__ import annotations

import io
import json
import os
import stat
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from visual_qa import __version__
from visual_qa.browser import (
    HEADLESS_ARGS,
    LOCAL_ONLY_HOST_RESOLVER_RULES,
    build_launch_kwargs,
    discover_browser_binary,
)
from visual_qa.cli import format_text_report, main
from visual_qa.models import SEVERITY_P0, SEVERITY_P1, AuditResult, Finding
from visual_qa.runner import _launch_browser


def _fake_result(p0_count: int = 0, p1_count: int = 0) -> AuditResult:
    p0 = [
        Finding(SEVERITY_P0, "broken_images", "1440x900", f"missing-{i}.png")
        for i in range(p0_count)
    ]
    p1 = [
        Finding(SEVERITY_P1, "tiny_text", "390x844", f"8px text {i}")
        for i in range(p1_count)
    ]
    return AuditResult(
        target="demo.html",
        resolved_url="file:///demo.html",
        out_dir="/tmp/out",
        contact_sheet="/tmp/out/contact-sheet.png",
        elapsed_sec=1.2,
        allow_remote=False,
        browser_source="local:chrome-headless-shell",
        p0=p0,
        p1=p1,
        viewports=[],
        timestamp=1700000000.0,
    )


class TestCLI(unittest.TestCase):
    def test_version_flag(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            with self.assertRaises(SystemExit) as ctx:
                main(["--version"])
        self.assertEqual(ctx.exception.code, 0)
        self.assertIn(__version__, buf.getvalue())

    def test_invalid_target_exit_2_text_and_json(self) -> None:
        err_buf = io.StringIO()
        with redirect_stderr(err_buf):
            rc = main(["https://example.com"])
        self.assertEqual(rc, 2)
        self.assertIn("local-only", err_buf.getvalue())

        out_buf = io.StringIO()
        with redirect_stdout(out_buf):
            rc_json = main(["https://example.com", "--json"])
        self.assertEqual(rc_json, 2)
        payload = json.loads(out_buf.getvalue())
        self.assertEqual(payload["exit_code"], 2)

    def test_strict_exit_codes(self) -> None:
        with patch("visual_qa.cli.run_visual_qa", return_value=_fake_result(0, 0)):
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["demo.html"]), 0)
                self.assertEqual(main(["demo.html", "--strict"]), 0)

        with patch("visual_qa.cli.run_visual_qa", return_value=_fake_result(0, 1)):
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["demo.html"]), 0)
                self.assertEqual(main(["demo.html", "--strict"]), 1)

        with patch("visual_qa.cli.run_visual_qa", return_value=_fake_result(1, 0)):
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["demo.html"]), 1)

    def test_json_output_and_report_schema(self) -> None:
        fake = _fake_result(1, 1)
        out_buf = io.StringIO()
        with patch("visual_qa.cli.run_visual_qa", return_value=fake), redirect_stdout(out_buf):
            rc = main(["demo.html", "--json"])
        self.assertEqual(rc, 1)
        data = json.loads(out_buf.getvalue())
        self.assertEqual(data["p0_count"], 1)
        self.assertEqual(data["p1_count"], 1)
        self.assertEqual(len(data["findings"]), 2)
        self.assertEqual(data["allow_remote"], False)
        self.assertIn("contact-sheet.png", data["contact_sheet"])

    def test_format_text_report(self) -> None:
        text = format_text_report(_fake_result(1, 1), strict=False)
        self.assertIn("visual-qa [FAIL]", text)
        self.assertIn("P0=1 P1=1", text)
        self.assertIn("[P0] [1440x900] broken_images", text)
        self.assertIn("[P1] [390x844] tiny_text", text)

    def test_browser_discovery_priority_and_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_bin = Path(tmp) / "fake-shell"
            fake_bin.write_text("#!/bin/sh\n", encoding="utf-8")
            if not sys.platform.startswith("win"):
                with self.assertRaises(FileNotFoundError):
                    discover_browser_binary(str(fake_bin))
            fake_bin.chmod(fake_bin.stat().st_mode | stat.S_IXUSR)

            path, source = discover_browser_binary(str(fake_bin))
            self.assertEqual(path, str(fake_bin.resolve()))
            self.assertEqual(source, "cli:--chrome")

            with self.assertRaises(FileNotFoundError):
                discover_browser_binary(str(Path(tmp) / "missing-shell"))

            with patch.dict(os.environ, {"CHROME_BIN": str(fake_bin)}, clear=False):
                env_path, env_source = discover_browser_binary(None)
                self.assertEqual(env_path, str(fake_bin.resolve()))
                self.assertEqual(env_source, "env:CHROME_BIN")

            with patch.dict(os.environ, {"CHROME_BIN": str(Path(tmp) / "bad")}, clear=False):
                with self.assertRaises(FileNotFoundError):
                    discover_browser_binary(None)

    def test_sandbox_off_only_when_explicitly_requested(self) -> None:
        self.assertNotIn("--no-sandbox", HEADLESS_ARGS)
        with patch.dict(os.environ, {}, clear=True):
            default_kw = build_launch_kwargs()
            self.assertNotIn("--no-sandbox", default_kw["args"])
            self.assertIn(f"--host-resolver-rules={LOCAL_ONLY_HOST_RESOLVER_RULES}", default_kw["args"])

            opt_in_kw = build_launch_kwargs(no_sandbox=True)
            self.assertIn("--no-sandbox", opt_in_kw["args"])

            remote_kw = build_launch_kwargs(allow_remote=True)
            self.assertFalse(any(arg.startswith("--host-resolver-rules=") for arg in remote_kw["args"]))
            self.assertNotIn("--no-sandbox", remote_kw["args"])

        with patch.dict(os.environ, {"VISUAL_QA_NO_SANDBOX": "1"}, clear=False):
            env_kw = build_launch_kwargs()
            self.assertIn("--no-sandbox", env_kw["args"])

    def test_launch_browser_wraps_errors_as_runtime_error(self) -> None:
        class _BrokenChromium:
            def launch(self, **kwargs):
                raise OSError("exec format error")

        class _FakePW:
            chromium = _BrokenChromium()

        with patch("visual_qa.runner.discover_browser_binary", return_value=("/fake/chrome", "cli:--chrome")):
            with self.assertRaises(RuntimeError) as ctx:
                _launch_browser(_FakePW(), "/fake/chrome")
            self.assertIn("exec format error", str(ctx.exception))

        with patch(
            "visual_qa.runner.discover_browser_binary", return_value=(None, "playwright-default")
        ), patch("visual_qa.runner.detect_system_browser", return_value="/sys/chrome"):
            with self.assertRaises(RuntimeError) as ctx2:
                _launch_browser(_FakePW(), None)
            self.assertIn("/sys/chrome", str(ctx2.exception))

        class _FallbackChromium:
            def launch(self, **kwargs):
                if "executable_path" not in kwargs:
                    raise OSError("playwright browser not installed")
                return "ok-browser"

        class _FallbackPW:
            chromium = _FallbackChromium()

        warn_buf = io.StringIO()
        with patch(
            "visual_qa.runner.discover_browser_binary", return_value=(None, "playwright-default")
        ), patch(
            "visual_qa.runner.detect_system_browser",
            return_value="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        ), patch("visual_qa.runner.sys.platform", "darwin"), redirect_stderr(warn_buf):
            browser, source = _launch_browser(_FallbackPW(), None)
        self.assertEqual(browser, "ok-browser")
        self.assertEqual(source, "system-fallback")
        self.assertIn("bounce the Dock icon", warn_buf.getvalue())

    def test_oserror_exits_cleanly_with_code_2(self) -> None:
        err_buf = io.StringIO()
        with patch("visual_qa.cli.run_visual_qa", side_effect=PermissionError("permission denied")):
            with redirect_stderr(err_buf):
                rc = main(["demo.html"])
        self.assertEqual(rc, 2)
        self.assertIn("permission denied", err_buf.getvalue())

        out_buf = io.StringIO()
        with patch("visual_qa.cli.run_visual_qa", side_effect=OSError("disk full")):
            with redirect_stdout(out_buf):
                rc_json = main(["demo.html", "--json"])
        self.assertEqual(rc_json, 2)
        payload = json.loads(out_buf.getvalue())
        self.assertEqual(payload["exit_code"], 2)
        self.assertIn("disk full", payload["error"])

    def test_cli_forwards_no_sandbox_flag(self) -> None:
        with patch("visual_qa.cli.run_visual_qa", return_value=_fake_result(0, 0)) as mock_run:
            with redirect_stdout(io.StringIO()):
                rc = main(["demo.html", "--no-sandbox"])
        self.assertEqual(rc, 0)
        self.assertTrue(mock_run.call_args.kwargs["no_sandbox"])


if __name__ == "__main__":
    unittest.main()
