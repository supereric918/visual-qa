"""Command-line interface for visual-qa."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Optional, Sequence

from . import __version__
from .inspector import DEFAULT_VIEWPORTS
from .models import AuditResult
from .runner import run_visual_qa


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="visual-qa",
        description=(
            "Capture a 4-viewport headless screenshot contact sheet and run "
            "9 deterministic DOM/optical QA checks on local pages or dev servers."
        ),
    )
    parser.add_argument(
        "target",
        help="Local .html/.htm file path or loopback preview URL (127.0.0.1 / localhost / ::1).",
    )
    parser.add_argument(
        "--out-dir",
        default="",
        help="Directory for screenshots and contact-sheet.png (defaults to a fresh temp dir).",
    )
    parser.add_argument(
        "--viewports",
        default=DEFAULT_VIEWPORTS,
        help=f"Comma-separated WxH viewports (default: {DEFAULT_VIEWPORTS}).",
    )
    parser.add_argument(
        "--wait-ms",
        type=int,
        default=450,
        help="Delay in ms after page load before capturing (default: 450).",
    )
    parser.add_argument(
        "--timeout-ms",
        type=int,
        default=12000,
        help="Navigation timeout in ms per viewport (default: 12000).",
    )
    parser.add_argument(
        "--chrome",
        default="",
        help="Explicit path to chrome-headless-shell / Chromium / Chrome binary (overrides CHROME_BIN).",
    )
    parser.add_argument(
        "--allow-remote",
        action="store_true",
        help="Allow auditing an explicit public http(s) preview URL (default: strict local-only).",
    )
    parser.add_argument(
        "--no-sandbox",
        action="store_true",
        help="Disable Chromium sandbox (only for restricted containers; also VISUAL_QA_NO_SANDBOX=1).",
    )
    parser.add_argument(
        "--report-json",
        default="",
        help="Optional path to write the full JSON audit report.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the audit result as JSON to stdout.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit with code 1 on P1 warnings as well as P0 errors.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def format_text_report(result: AuditResult, *, strict: bool = False) -> str:
    """Format an AuditResult as a compact human-readable summary."""
    rc = result.exit_code(strict=strict)
    status = "PASS" if rc == 0 else "FAIL"
    lines = [
        f"visual-qa [{status}] {result.target} | {result.elapsed_sec}s | "
        f"P0={result.p0_count} P1={result.p1_count}",
    ]
    if result.contact_sheet:
        lines.append(f"Contact sheet: {result.contact_sheet}")
    for finding in result.p0:
        lines.append(f"  [P0] {finding.format_line()}")
    for finding in result.p1:
        lines.append(f"  [P1] {finding.format_line()}")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        result = run_visual_qa(
            args.target,
            out_dir=args.out_dir,
            viewports_spec=args.viewports,
            wait_ms=max(0, args.wait_ms),
            timeout_ms=max(1000, args.timeout_ms),
            chrome_path=args.chrome or None,
            allow_remote=args.allow_remote,
            no_sandbox=args.no_sandbox,
            report_json=args.report_json or None,
        )
    except (ValueError, FileNotFoundError, RuntimeError, OSError) as exc:
        if args.json:
            print(json.dumps({"error": str(exc), "exit_code": 2}, ensure_ascii=False))
        else:
            print(f"visual-qa error: {exc}", file=sys.stderr)
        return 2

    rc = result.exit_code(strict=args.strict)
    if args.json:
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(format_text_report(result, strict=args.strict))
    return rc
