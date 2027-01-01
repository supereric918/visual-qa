"""Orchestration runner for multi-viewport visual QA audits."""

from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .browser import (
    build_launch_kwargs,
    detect_system_browser,
    discover_browser_binary,
    load_playwright,
)
from .contact_sheet import build_contact_sheet
from .inspector import (
    DEFAULT_VIEWPORTS,
    DOM_INSPECT_JS,
    aggregate_viewport_findings,
    detect_dual_logo_mismatch,
    parse_viewports,
)
from .models import SEVERITY_P0, SEVERITY_P1, AuditResult, Finding, Viewport, ViewportReport
from .security import is_allowed_runtime_url, validate_target

CONTACT_SHEET_FILENAME = "contact-sheet.png"


def _launch_browser(
    pw: Any,
    explicit_chrome: Optional[str],
    *,
    no_sandbox: bool = False,
    allow_remote: bool = False,
) -> Tuple[Any, str]:
    binary, source = discover_browser_binary(explicit_chrome)
    launch_kwargs = build_launch_kwargs(
        binary,
        no_sandbox=no_sandbox,
        allow_remote=allow_remote,
    )
    try:
        return pw.chromium.launch(**launch_kwargs), source
    except Exception as exc:
        if binary is not None or explicit_chrome:
            raise RuntimeError(
                f"Failed to launch headless browser ({source}: {binary or explicit_chrome}): {exc}\n"
                "Verify the binary is runnable or pass `--no-sandbox` inside restricted containers."
            ) from exc
        fallback = detect_system_browser()
        if not fallback:
            raise RuntimeError(
                f"Failed to launch Playwright Chromium ({exc}).\n"
                "Run `playwright install chromium-headless-shell` or pass `--chrome /path/to/chrome-headless-shell`."
            ) from exc
        if (
            sys.platform == "darwin"
            and ".app/" in fallback
            and "chrome-headless-shell" not in Path(fallback).name.lower()
        ):
            print(
                f"visual-qa warning: falling back to macOS app bundle ({fallback}), which may briefly "
                "bounce the Dock icon. Install `chrome-headless-shell` (or run "
                "`playwright install chromium-headless-shell`) for zero Dock bounce.",
                file=sys.stderr,
            )
        fallback_kwargs = build_launch_kwargs(
            fallback,
            no_sandbox=no_sandbox,
            allow_remote=allow_remote,
        )
        try:
            return pw.chromium.launch(**fallback_kwargs), "system-fallback"
        except Exception as fallback_exc:
            raise RuntimeError(
                f"Failed to launch fallback system browser ({fallback}): {fallback_exc}\n"
                "Run `playwright install chromium-headless-shell` or pass `--chrome /path/to/chrome-headless-shell`."
            ) from fallback_exc


def run_visual_qa(
    target: str,
    *,
    out_dir: str = "",
    viewports_spec: str = DEFAULT_VIEWPORTS,
    wait_ms: int = 450,
    timeout_ms: int = 12000,
    chrome_path: Optional[str] = None,
    allow_remote: bool = False,
    no_sandbox: bool = False,
    report_json: Optional[str] = None,
) -> AuditResult:
    """Capture screenshots across viewports and run all 9 visual QA checks.

    Raises ``ValueError`` for invalid targets/viewports, ``FileNotFoundError``
    for missing browser overrides, and ``RuntimeError`` if Playwright cannot run.
    """
    t0 = time.time()
    url, slug, err = validate_target(target, allow_remote=allow_remote)
    if err or not url or not slug:
        raise ValueError(err or "Invalid target.")

    viewports = parse_viewports(viewports_spec)
    sync_playwright = load_playwright()

    if out_dir:
        out_path = Path(out_dir).expanduser().resolve()
        out_path.mkdir(parents=True, exist_ok=True)
    else:
        out_path = Path(tempfile.mkdtemp(prefix=f"visual-qa-{slug}-"))

    p0_findings: List[Finding] = []
    p1_findings: List[Finding] = []
    vp_reports: List[ViewportReport] = []
    shot_records: List[Tuple[str, Path]] = []
    status_by_label: Dict[str, Tuple[int, int]] = {}
    largest_desktop: Optional[Tuple[Viewport, Path, List[Dict[str, Any]]]] = None
    browser_source = "unknown"

    with sync_playwright() as pw:
        browser, browser_source = _launch_browser(
            pw,
            chrome_path,
            no_sandbox=no_sandbox,
            allow_remote=allow_remote,
        )
        try:
            for vp in viewports:
                ctx = browser.new_context(
                    viewport={"width": vp.width, "height": vp.height},
                    device_scale_factor=vp.device_scale_factor,
                    is_mobile=vp.is_mobile,
                    has_touch=vp.is_mobile,
                )
                blocked_external: List[str] = []

                def _route_guard(route: Any, _blocked: List[str] = blocked_external) -> None:
                    req_url = route.request.url
                    if is_allowed_runtime_url(req_url, allow_remote=allow_remote):
                        route.continue_()
                    else:
                        if len(_blocked) < 10:
                            _blocked.append(req_url[:120])
                        route.abort("blockedbyclient")

                ctx.route("**/*", _route_guard)
                page = ctx.new_page()
                js_errors: List[str] = []
                req_fails: List[str] = []

                page.on(
                    "pageerror",
                    lambda exc, _errs=js_errors: _errs.append(f"pageerror: {str(exc)[:140]}"),
                )
                page.on(
                    "console",
                    lambda msg, _errs=js_errors: _errs.append(f"console.error: {msg.text[:140]}")
                    if msg.type == "error"
                    and "favicon.ico" not in msg.text
                    and "ERR_BLOCKED_BY_CLIENT" not in msg.text
                    else None,
                )
                page.on(
                    "requestfailed",
                    lambda req, _fails=req_fails: _fails.append(req.url[:120])
                    if is_allowed_runtime_url(req.url, allow_remote=allow_remote)
                    and "favicon.ico" not in req.url
                    else None,
                )

                try:
                    page.goto(url, wait_until="load", timeout=timeout_ms)
                    if not is_allowed_runtime_url(page.url, allow_remote=allow_remote):
                        finding = Finding(
                            severity=SEVERITY_P0,
                            check="blocked_redirect",
                            viewport=vp.label,
                            message=f"non-local redirect blocked: {page.url[:120]}",
                        )
                        p0_findings.append(finding)
                        vp_reports.append(
                            ViewportReport(
                                viewport=vp.label,
                                screenshot="",
                                js_errors=js_errors,
                                local_request_failed=req_fails,
                                blocked_external=blocked_external,
                                p0_count=1,
                            )
                        )
                        continue
                    if wait_ms > 0:
                        page.wait_for_timeout(wait_ms)

                    shot_file = out_path / f"{vp.label}.png"
                    page.screenshot(path=str(shot_file), full_page=False)
                    metrics: Dict[str, Any] = page.evaluate(
                        DOM_INSPECT_JS,
                        {"isMobile": vp.is_mobile, "expectedWidth": vp.width},
                    )
                except Exception as exc:
                    finding = Finding(
                        severity=SEVERITY_P0,
                        check="page_load_failed",
                        viewport=vp.label,
                        message=str(exc)[:160],
                    )
                    p0_findings.append(finding)
                    vp_reports.append(
                        ViewportReport(
                            viewport=vp.label,
                            screenshot="",
                            js_errors=js_errors,
                            local_request_failed=req_fails,
                            blocked_external=blocked_external,
                            p0_count=1,
                        )
                    )
                    continue
                finally:
                    ctx.close()

                vp_p0, vp_p1 = aggregate_viewport_findings(vp, metrics, js_errors)
                p0_findings.extend(vp_p0)
                p1_findings.extend(vp_p1)

                display_label = vp.display_label
                shot_records.append((display_label, shot_file))
                status_by_label[display_label] = (len(vp_p0), len(vp_p1))

                if not vp.is_mobile and (largest_desktop is None or vp.width > largest_desktop[0].width):
                    largest_desktop = (vp, shot_file, metrics.get("headerLogos") or [])

                vp_reports.append(
                    ViewportReport(
                        viewport=vp.label,
                        screenshot=str(shot_file),
                        js_errors=js_errors,
                        local_request_failed=req_fails,
                        blocked_external=blocked_external,
                        overflow=bool(metrics.get("overflow")),
                        scroll_width=int(metrics.get("scrollW") or 0),
                        broken_images=len(metrics.get("brokenImages") or []),
                        ghost_checkmarks=len(metrics.get("ghostCheckmarks") or []),
                        tiny_text=len(metrics.get("tinyTexts") or []),
                        orphan_cjk=len(metrics.get("orphanCjk") or []),
                        border_overlap_clash=len(metrics.get("borderClashes") or []),
                        sticky_total_h=int(metrics.get("stickyTotalH") or 0),
                        sticky_ratio=float(metrics.get("stickyRatio") or 0),
                        p0_count=len(vp_p0),
                        p1_count=len(vp_p1),
                    )
                )
        finally:
            browser.close()

    # Check dual-logo optical height balance on the widest desktop viewport.
    if largest_desktop is not None:
        lg_vp, lg_shot, lg_boxes = largest_desktop
        logo_msgs = detect_dual_logo_mismatch(
            lg_shot, lg_boxes, dpr=lg_vp.device_scale_factor
        )
        for msg in logo_msgs:
            finding = Finding(
                severity=SEVERITY_P1,
                check="dual_logo_optical_mismatch",
                viewport=lg_vp.label,
                message=msg,
            )
            p1_findings.append(finding)
            display_label = lg_vp.display_label
            if display_label in status_by_label:
                old_p0, old_p1 = status_by_label[display_label]
                status_by_label[display_label] = (old_p0, old_p1 + 1)
            for report in vp_reports:
                if report.viewport == lg_vp.label:
                    report.p1_count += 1
                    break

    contact_sheet_path = out_path / CONTACT_SHEET_FILENAME
    built = build_contact_sheet(
        shot_records,
        contact_sheet_path,
        status_by_label=status_by_label,
    )

    result = AuditResult(
        target=target,
        resolved_url=url,
        out_dir=str(out_path),
        contact_sheet=str(built) if built and built.is_file() else "",
        elapsed_sec=round(time.time() - t0, 2),
        allow_remote=allow_remote,
        browser_source=browser_source,
        p0=p0_findings,
        p1=p1_findings,
        viewports=vp_reports,
        timestamp=time.time(),
    )

    if report_json:
        report_path = Path(report_json).expanduser().resolve()
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(
            json.dumps(result.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    return result
