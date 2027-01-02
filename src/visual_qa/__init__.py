"""visual-qa: multi-viewport headless screenshot contact sheet & DOM/optical auditor."""

from .inspector import DEFAULT_VIEWPORTS, parse_viewports
from .models import SEVERITY_P0, SEVERITY_P1, AuditResult, Finding, Viewport, ViewportReport
from .runner import run_visual_qa
from .security import is_allowed_runtime_url, validate_target

__version__ = "1.0.0"

__all__ = [
    "__version__",
    "DEFAULT_VIEWPORTS",
    "SEVERITY_P0",
    "SEVERITY_P1",
    "AuditResult",
    "Finding",
    "Viewport",
    "ViewportReport",
    "is_allowed_runtime_url",
    "parse_viewports",
    "run_visual_qa",
    "validate_target",
]
