"""Core data models for visual-qa."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

SEVERITY_P0 = "P0"
SEVERITY_P1 = "P1"


@dataclass(frozen=True)
class Viewport:
    """Viewport dimensions and device emulation settings."""

    width: int
    height: int

    @property
    def label(self) -> str:
        return f"{self.width}x{self.height}"

    @property
    def is_mobile(self) -> bool:
        return self.width <= 480

    @property
    def device_scale_factor(self) -> float:
        return 2.0 if self.is_mobile else 1.0

    @property
    def display_label(self) -> str:
        return f"{self.label} (Mobile)" if self.is_mobile else self.label


@dataclass(frozen=True)
class Finding:
    """A single visual or DOM audit finding."""

    severity: str
    check: str
    viewport: str
    message: str

    def format_line(self) -> str:
        return f"[{self.viewport}] {self.check}: {self.message}"

    def to_dict(self) -> Dict[str, str]:
        return {
            "severity": self.severity,
            "check": self.check,
            "viewport": self.viewport,
            "message": self.message,
        }


@dataclass
class ViewportReport:
    """Per-viewport metrics and artifact paths."""

    viewport: str
    screenshot: str
    js_errors: List[str] = field(default_factory=list)
    local_request_failed: List[str] = field(default_factory=list)
    blocked_external: List[str] = field(default_factory=list)
    overflow: bool = False
    scroll_width: int = 0
    broken_images: int = 0
    ghost_checkmarks: int = 0
    tiny_text: int = 0
    orphan_cjk: int = 0
    border_overlap_clash: int = 0
    sticky_total_h: int = 0
    sticky_ratio: float = 0.0
    p0_count: int = 0
    p1_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "viewport": self.viewport,
            "screenshot": self.screenshot,
            "js_errors": self.js_errors,
            "local_request_failed": self.local_request_failed,
            "blocked_external": self.blocked_external,
            "overflow": self.overflow,
            "scroll_width": self.scroll_width,
            "broken_images": self.broken_images,
            "ghost_checkmarks": self.ghost_checkmarks,
            "tiny_text": self.tiny_text,
            "orphan_cjk": self.orphan_cjk,
            "border_overlap_clash": self.border_overlap_clash,
            "sticky_total_h": self.sticky_total_h,
            "sticky_ratio": self.sticky_ratio,
            "p0_count": self.p0_count,
            "p1_count": self.p1_count,
        }


@dataclass
class AuditResult:
    """Aggregated multi-viewport audit result."""

    target: str
    resolved_url: str
    out_dir: str
    contact_sheet: str
    elapsed_sec: float
    allow_remote: bool
    browser_source: str
    p0: List[Finding] = field(default_factory=list)
    p1: List[Finding] = field(default_factory=list)
    viewports: List[ViewportReport] = field(default_factory=list)
    timestamp: float = 0.0

    @property
    def p0_count(self) -> int:
        return len(self.p0)

    @property
    def p1_count(self) -> int:
        return len(self.p1)

    def exit_code(self, *, strict: bool = False) -> int:
        if self.p0_count > 0:
            return 1
        if strict and self.p1_count > 0:
            return 1
        return 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "target": self.target,
            "resolved_url": self.resolved_url,
            "out_dir": self.out_dir,
            "contact_sheet": self.contact_sheet,
            "elapsed_sec": self.elapsed_sec,
            "allow_remote": self.allow_remote,
            "browser_source": self.browser_source,
            "p0_count": self.p0_count,
            "p1_count": self.p1_count,
            "p0": [f.format_line() for f in self.p0],
            "p1": [f.format_line() for f in self.p1],
            "findings": [f.to_dict() for f in (*self.p0, *self.p1)],
            "viewports": [vp.to_dict() for vp in self.viewports],
            "timestamp": self.timestamp,
        }
