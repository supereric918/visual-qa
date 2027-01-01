"""Target and runtime network safety checks.

By default, visual-qa operates strictly in local-only mode:
- Local `.html` / `.htm` files
- Loopback preview servers (`127.0.0.1`, `localhost`, `::1`)

Remote HTTP(S) URLs are rejected unless `--allow-remote` is explicitly passed.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Optional, Tuple
from urllib.parse import unquote, urlsplit

LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
ALLOWED_FILE_SUFFIXES = frozenset({".html", ".htm"})
_URI_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
# Avoid treating Windows drive letters like "C:\page.html" as URI schemes.
_WINDOWS_DRIVE_RE = re.compile(r"^[a-zA-Z]:[\\/]")
_WINDOWS_URI_PATH_RE = re.compile(r"^/[A-Za-z]:(?:/|$)")


def _has_unsafe_url_chars(value: str) -> bool:
    """Reject backslashes and ASCII control characters inside URLs."""
    return "\\" in value or any(ord(ch) < 32 or ord(ch) == 127 for ch in value)


def _has_userinfo(sp_netloc: str, sp_username: Optional[str], sp_password: Optional[str]) -> bool:
    return sp_username is not None or sp_password is not None or "@" in sp_netloc


def _parse_file_uri_path(raw_path: str) -> str:
    """Decode a ``file://`` URI path and strip the leading slash for Windows drive paths."""
    decoded = unquote(raw_path)
    if _WINDOWS_URI_PATH_RE.match(decoded):
        if sys.platform == "win32" or re.match(r"^/[A-Za-z]:/", decoded):
            return decoded[1:]
    return decoded


def is_loopback_host(hostname: Optional[str]) -> bool:
    """Return True only for canonical loopback hosts."""
    if not hostname:
        return False
    return hostname.strip().lower().rstrip(".") in LOOPBACK_HOSTS


def is_allowed_runtime_url(raw_url: str, *, allow_remote: bool = False) -> bool:
    """Return True if a browser request or redirect URL is permitted."""
    url = (raw_url or "").strip()
    if not url:
        return False
    low = url.lower()

    if low.startswith(("data:", "about:")):
        return True

    if low.startswith("blob:"):
        inner = url[5:]
        if not inner or _has_unsafe_url_chars(inner):
            return False
        inner_low = inner.lower()
        if inner_low == "null" or inner_low.startswith("null/"):
            return True
        inner_sp = urlsplit(inner)
        if inner_sp.scheme.lower() in ("http", "https", "file"):
            return is_allowed_runtime_url(inner, allow_remote=allow_remote)
        return False

    sp = urlsplit(url)
    scheme = sp.scheme.lower()

    if scheme == "file":
        if _has_unsafe_url_chars(url):
            return False
        return sp.netloc.lower() in ("", "localhost")

    if scheme in ("http", "https"):
        if _has_unsafe_url_chars(url):
            return False
        if not allow_remote and _has_userinfo(sp.netloc, sp.username, sp.password):
            return False
        if is_loopback_host(sp.hostname):
            return True
        return allow_remote and bool(sp.hostname)

    return False


def _sanitize_slug(raw: str, fallback: str = "page", max_len: int = 48) -> str:
    slug = re.sub(r"[^A-Za-z0-9\u4e00-\u9fff_-]+", "-", raw).strip("-")
    return slug[:max_len] or fallback


def validate_target(
    raw: str,
    *,
    allow_remote: bool = False,
) -> Tuple[Optional[str], Optional[str], str]:
    """Validate and resolve a CLI target into ``(url, slug, error_message)``.

    Returns ``(resolved_url, slug, "")`` on success or ``(None, None, reason)``
    when the target is invalid or blocked by the local-only policy.
    """
    target = (raw or "").strip()
    if not target:
        return None, None, "Missing target (local .html/.htm file path or loopback preview URL)."

    low = target.lower()

    if low.startswith(("http://", "https://")):
        if _has_unsafe_url_chars(target):
            return None, None, f"Invalid URL (contains backslash or control characters): {target}"
        sp = urlsplit(target)
        host = sp.hostname
        if not host:
            return None, None, f"Invalid URL (missing hostname): {target}"
        if not allow_remote and _has_userinfo(sp.netloc, sp.username, sp.password):
            return (
                None,
                None,
                f"Refusing URL with userinfo credentials in local-only mode: {target}",
            )
        if not is_loopback_host(host) and not allow_remote:
            return (
                None,
                None,
                "Refusing to access non-local URL in local-only mode: "
                f"{target}\n"
                "Pass a local .html/.htm file or loopback URL (127.0.0.1 / localhost / ::1), "
                "or explicitly opt in with --allow-remote for your own preview site.",
            )
        host_slug = "ipv6-localhost" if host == "::1" else host
        path_part = sp.path.strip("/") or "root"
        port_part = sp.port or (443 if sp.scheme == "https" else 80)
        slug = _sanitize_slug(f"{host_slug}-{port_part}-{path_part}", "local")
        return target, slug, ""

    if low.startswith("file://"):
        if _has_unsafe_url_chars(target):
            return None, None, f"Invalid file URI (contains backslash or control characters): {target}"
        sp = urlsplit(target)
        if sp.netloc.lower() not in ("", "localhost"):
            return None, None, f"Refusing remote file URI host: {target}"
        file_path = Path(_parse_file_uri_path(sp.path)).expanduser().resolve()
    elif _URI_SCHEME_RE.match(target) and not _WINDOWS_DRIVE_RE.match(target):
        return None, None, f"Unsupported URL scheme: {target}"
    else:
        file_path = Path(target).expanduser().resolve()

    if not file_path.is_file():
        return None, None, f"Target file does not exist: {file_path}"
    if file_path.suffix.lower() not in ALLOWED_FILE_SUFFIXES:
        return (
            None,
            None,
            f"Unsupported file type (expected .html or .htm): {file_path}",
        )

    slug = _sanitize_slug(file_path.stem, "page", max_len=40)
    return file_path.as_uri(), slug, ""
