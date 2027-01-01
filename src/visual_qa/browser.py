"""Cross-platform headless browser discovery and Playwright loader."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

HEADLESS_ARGS: Tuple[str, ...] = (
    "--disable-gpu",
    "--hide-scrollbars",
    "--disable-dev-shm-usage",
)

LOCAL_ONLY_HOST_RESOLVER_RULES = (
    "MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1, EXCLUDE ::1"
)


def _system_browser_candidates() -> List[Path]:
    """Return platform-specific Chromium / Chrome / Edge candidate paths."""
    candidates: List[Path] = []
    if sys.platform == "darwin":
        candidates.extend(
            [
                Path("/Applications/Chromium.app/Contents/MacOS/Chromium"),
                Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
                Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
            ]
        )
    elif sys.platform.startswith("win"):
        for env_key in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            base = os.environ.get(env_key)
            if not base:
                continue
            root = Path(base)
            candidates.extend(
                [
                    root / "Google" / "Chrome" / "Application" / "chrome.exe",
                    root / "Chromium" / "Application" / "chrome.exe",
                    root / "Microsoft" / "Edge" / "Application" / "msedge.exe",
                ]
            )
    else:
        for cmd in ("chromium", "chromium-browser", "google-chrome", "microsoft-edge"):
            found = shutil.which(cmd)
            if found:
                candidates.append(Path(found))
    return candidates


def _is_usable_binary(path: Path) -> bool:
    if not path.is_file():
        return False
    if sys.platform.startswith("win"):
        return True
    return os.access(path, os.X_OK)


def detect_system_browser() -> Optional[str]:
    """Find a system-installed Chromium-based browser as a last-resort fallback."""
    for candidate in _system_browser_candidates():
        if _is_usable_binary(candidate):
            return str(candidate)
    return None


def discover_browser_binary(
    explicit_path: Optional[str] = None,
) -> Tuple[Optional[str], str]:
    """Resolve the preferred headless browser binary.

    Priority:
    1. Explicit ``--chrome`` CLI option
    2. ``CHROME_BIN`` environment variable
    3. ``~/.local/bin/chrome-headless-shell`` (avoids macOS Dock bounce)
    4. ``chrome-headless-shell`` on ``PATH``
    5. Playwright's bundled headless shell (returns ``None``)
    """
    if explicit_path:
        path = Path(explicit_path).expanduser().resolve()
        if not _is_usable_binary(path):
            raise FileNotFoundError(f"Browser binary not found or not executable (--chrome): {path}")
        return str(path), "cli:--chrome"

    env_bin = (os.environ.get("CHROME_BIN") or "").strip()
    if env_bin:
        path = Path(env_bin).expanduser().resolve()
        if not _is_usable_binary(path):
            raise FileNotFoundError(f"Browser binary not found or not executable (CHROME_BIN): {path}")
        return str(path), "env:CHROME_BIN"

    local_shell = Path.home() / ".local" / "bin" / "chrome-headless-shell"
    if _is_usable_binary(local_shell):
        return str(local_shell), "local:chrome-headless-shell"

    on_path = shutil.which("chrome-headless-shell")
    if on_path and _is_usable_binary(Path(on_path)):
        return on_path, "path:chrome-headless-shell"

    return None, "playwright-default"


def build_launch_kwargs(
    executable_path: Optional[str] = None,
    *,
    no_sandbox: bool = False,
    allow_remote: bool = False,
) -> Dict[str, Any]:
    """Construct keyword arguments for ``playwright.chromium.launch``."""
    args: List[str] = list(HEADLESS_ARGS)
    if not allow_remote:
        args.append(f"--host-resolver-rules={LOCAL_ONLY_HOST_RESOLVER_RULES}")
    if no_sandbox or os.environ.get("VISUAL_QA_NO_SANDBOX") == "1":
        args.append("--no-sandbox")
    kwargs: Dict[str, Any] = {
        "headless": True,
        "args": args,
    }
    if executable_path:
        kwargs["executable_path"] = executable_path
    return kwargs


def load_playwright() -> Any:
    """Import Playwright's sync entrypoint or raise an actionable error."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "Playwright is required for headless rendering.\n"
            "Install it with:\n"
            "  pip install playwright && playwright install chromium-headless-shell"
        ) from exc
    return sync_playwright
