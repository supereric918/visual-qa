---
name: visual-qa
description: Capture a 4-viewport headless screenshot contact sheet and run 9 deterministic DOM/optical visual QA checks after editing any frontend HTML, CSS, or JS page.
---

# visual-qa

Use this skill **every time you create or edit a frontend page** (HTML, CSS, JS, React/Vue/Vite preview) before telling the user it looks good.

## Why

Text-only edits leave blind spots: broken images, horizontal overflow on `390x844` mobile, unchecked checkboxes displaying ghost SVG checkmarks, tiny unreadable text, asymmetric rounded borders, bloated sticky headers, and unbalanced dual header logos.

## Command

Local static HTML file:

```bash
visual-qa path/to/index.html --out-dir /tmp/vqa-check
```

Local dev server (`127.0.0.1`, `localhost`, or `::1` only):

```bash
visual-qa http://127.0.0.1:5173/ --out-dir /tmp/vqa-check --strict
```

Optional JSON report file (no files written outside `--out-dir` unless requested):

```bash
visual-qa path/to/index.html --out-dir /tmp/vqa-check --report-json /tmp/vqa-check/report.json
```

Only use `--allow-remote` when the user explicitly asks to audit their own public preview URL.

## Workflow for Coding Agents

1. Run `visual-qa <target> --out-dir <temp-dir>` (use `--strict` when polishing UI).
2. Read the stdout summary and fix every `[P0]` issue (and `[P1]` warnings unless intentionally justified).
3. Open `<temp-dir>/contact-sheet.png` with your image-viewing / `read` tool and visually inspect all 4 viewports (`1920x1080`, `1440x900`, `1280x720`, `390x844`).
4. Re-run `visual-qa` after fixes until exit code is `0` and the contact sheet looks genuinely clean.
5. Delete or clean up temporary screenshots before finishing if they live inside the repo.

## Checks Covered

- **P0 (blocking, exit 1):** `js_errors`, `broken_images`, `horizontal_overflow`, `ghost_checkmarks`
- **P1 (warning, exit 1 with `--strict`):** `tiny_text`, `orphan_cjk_lines`, `dual_logo_optical_mismatch`, `border_overlap_clash`, `sticky_viewport_bloat`

## Safety Rules

- Local-only by default: never scan third-party sites or reuse the user's browser profile/cookies.
- Runs in a fresh isolated headless browser context (`chrome-headless-shell` preferred to avoid macOS Dock bouncing).
- Never claim visual sign-off without actually inspecting `contact-sheet.png`.
