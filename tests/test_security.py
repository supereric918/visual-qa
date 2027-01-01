"""Unit tests for local-only target and runtime URL security."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from visual_qa.security import (
    _parse_file_uri_path,
    is_allowed_runtime_url,
    is_loopback_host,
    validate_target,
)


class TestSecurity(unittest.TestCase):
    def test_loopback_hosts(self) -> None:
        self.assertTrue(is_loopback_host("127.0.0.1"))
        self.assertTrue(is_loopback_host("localhost"))
        self.assertTrue(is_loopback_host("LOCALHOST."))
        self.assertTrue(is_loopback_host("::1"))
        self.assertFalse(is_loopback_host("example.com"))
        self.assertFalse(is_loopback_host("127.0.0.1.evil.com"))
        self.assertFalse(is_loopback_host(None))

    def test_validate_target_empty(self) -> None:
        url, slug, err = validate_target("   ")
        self.assertIsNone(url)
        self.assertIsNone(slug)
        self.assertIn("Missing target", err)

    def test_validate_target_loopback_urls(self) -> None:
        for raw in (
            "http://127.0.0.1:5173/",
            "http://localhost:3000/app",
            "https://localhost:8443/preview",
            "http://[::1]:8080/dashboard",
        ):
            url, slug, err = validate_target(raw)
            self.assertEqual(err, "", f"unexpected error for {raw}: {err}")
            self.assertEqual(url, raw)
            self.assertTrue(slug)

    def test_validate_target_blocks_remote_and_spoofed_hosts(self) -> None:
        for raw in (
            "https://example.com",
            "http://example.com/index.html",
            "http://127.0.0.1.evil.com/",
            "http://localhost@evil.com/",
            "http://user@127.0.0.1/",
            "http://evil.com\\@127.0.0.1/",
            "http://127.0.0.1/\r\nX-Injected: 1",
            "file:///tmp/evil\\index.html",
            "http://evil.com/localhost",
            "ftp://127.0.0.1/index.html",
            "javascript:alert(1)",
            "chrome://settings",
        ):
            url, _, err = validate_target(raw, allow_remote=False)
            self.assertIsNone(url, f"should block {raw}")
            self.assertTrue(err)

    def test_validate_target_blocks_backslash_even_with_allow_remote(self) -> None:
        for raw in (
            "http://evil.com\\@127.0.0.1/",
            "http://example.com/\x00index.html",
        ):
            url, _, err = validate_target(raw, allow_remote=True)
            self.assertIsNone(url, f"should block {raw}")
            self.assertTrue(err)

    def test_windows_file_uri_strips_leading_slash(self) -> None:
        self.assertEqual(_parse_file_uri_path("/C:/demo/index.html"), "C:/demo/index.html")
        with mock.patch("visual_qa.security.sys.platform", "win32"):
            self.assertEqual(_parse_file_uri_path("/D:/sites/app%201.html"), "D:/sites/app 1.html")
        captured: list[str] = []

        class _FakePath:
            def __init__(self, value: str) -> None:
                captured.append(value)

            def expanduser(self) -> _FakePath:
                return self

            def resolve(self) -> _FakePath:
                return self

            def is_file(self) -> bool:
                return False

            def __str__(self) -> str:
                return captured[-1]

        with mock.patch("visual_qa.security.Path", _FakePath):
            url, _, err = validate_target("file:///C:/demo/index.html")
        self.assertIsNone(url)
        self.assertEqual(captured, ["C:/demo/index.html"])
        self.assertIn("C:/demo/index.html", err)

    def test_validate_target_allow_remote_permits_http_and_https_only(self) -> None:
        url, slug, err = validate_target("https://preview.example.com/landing", allow_remote=True)
        self.assertEqual(err, "")
        self.assertEqual(url, "https://preview.example.com/landing")
        self.assertIn("preview-example-com", slug or "")

        for raw in ("ftp://example.com/a", "javascript:void(0)"):
            blocked, _, blocked_err = validate_target(raw, allow_remote=True)
            self.assertIsNone(blocked)
            self.assertTrue(blocked_err)

    def test_validate_target_local_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_file = Path(tmp) / "hello world.html"
            html_file.write_text("<html></html>", encoding="utf-8")
            htm_file = Path(tmp) / "alt.HTM"
            htm_file.write_text("<html></html>", encoding="utf-8")
            txt_file = Path(tmp) / "notes.txt"
            txt_file.write_text("hello", encoding="utf-8")

            url, slug, err = validate_target(str(html_file))
            self.assertEqual(err, "")
            self.assertTrue((url or "").startswith("file://"))
            self.assertEqual(slug, "hello-world")

            url_uri, _, err_uri = validate_target(html_file.as_uri())
            self.assertEqual(err_uri, "")
            self.assertEqual(url_uri, html_file.resolve().as_uri())

            _, _, err_htm = validate_target(str(htm_file))
            self.assertEqual(err_htm, "")

            _, _, err_txt = validate_target(str(txt_file))
            self.assertIn(".html or .htm", err_txt)

            _, _, err_missing = validate_target(str(Path(tmp) / "nope.html"))
            self.assertIn("does not exist", err_missing)

            _, _, err_remote_file = validate_target("file://evil.example/etc/passwd.html")
            self.assertIn("remote file URI", err_remote_file)

    def test_runtime_url_guard(self) -> None:
        self.assertTrue(is_allowed_runtime_url("file:///tmp/index.html"))
        self.assertTrue(is_allowed_runtime_url("file://localhost/tmp/index.html"))
        self.assertFalse(is_allowed_runtime_url("file://evil.com/tmp/index.html"))
        self.assertTrue(is_allowed_runtime_url("data:image/png;base64,abc"))
        self.assertTrue(is_allowed_runtime_url("blob:http://localhost:3000/123"))
        self.assertTrue(is_allowed_runtime_url("blob:null/550e8400-e29b-41d4-a716-446655440000"))
        self.assertFalse(is_allowed_runtime_url("blob:https://evil.com/abc"))
        self.assertFalse(is_allowed_runtime_url("blob:null.evil.com/abc"))
        self.assertFalse(is_allowed_runtime_url("blob:http://user@127.0.0.1/abc"))
        self.assertFalse(is_allowed_runtime_url("blob:javascript:alert(1)"))
        self.assertTrue(is_allowed_runtime_url("about:blank"))
        self.assertTrue(is_allowed_runtime_url("http://127.0.0.1:4173/app.js"))
        self.assertTrue(is_allowed_runtime_url("http://[::1]:4173/style.css"))
        self.assertFalse(is_allowed_runtime_url("http://user@127.0.0.1/app.js"))
        self.assertFalse(is_allowed_runtime_url("http://evil.com\\@127.0.0.1/"))
        self.assertFalse(is_allowed_runtime_url("http://127.0.0.1/\napp.js"))
        self.assertFalse(is_allowed_runtime_url("file:///tmp/a\\b.html"))
        self.assertFalse(is_allowed_runtime_url("https://cdn.example.com/app.js"))
        self.assertFalse(is_allowed_runtime_url("http://127.0.0.1.evil.com/x.js"))
        self.assertFalse(is_allowed_runtime_url("ws://127.0.0.1:5173/"))
        self.assertTrue(is_allowed_runtime_url("https://cdn.example.com/app.js", allow_remote=True))
        self.assertFalse(is_allowed_runtime_url("http://evil.com\\@127.0.0.1/", allow_remote=True))


if __name__ == "__main__":
    unittest.main()
