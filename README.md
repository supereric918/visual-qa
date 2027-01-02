<div align="center">

**English** &nbsp;|&nbsp; **[👉 简体中文文档 (Chinese)](README.zh-CN.md)**

# `visual-qa`

**Don't take an agent's word for "looks fixed"—give it eyes across four viewports before handoff.**

One command. **~2.5s warm / ~5.7s cold.** Stitches `1920 / 1440 / 1280 / 390px` viewports into one color-coded contact sheet plus **9 deterministic DOM & optical checks** (including pixel-measured dual-logo alignment, ghost checkmarks, CJK orphan chars, and exact offending overflow elements)—**100% local-only by default, zero macOS Dock bounce, bundled `SKILL.md`**.

[![CI](https://github.com/supereric918/visual-qa/actions/workflows/ci.yml/badge.svg)](https://github.com/supereric918/visual-qa/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-22c55e)](LICENSE)
[![Local-Only by Default](https://img.shields.io/badge/security-local--only-0f172a)](SECURITY.md)

<br>

<img src="assets/hero-en.jpg" alt="visual-qa — Give coding agents eyes across four viewports" width="900">

<sub>Measured locally: <strong>2.55s</strong> to catch <strong>P0=13 P1=9</strong> on <code>examples/buggy-page.html</code>, <strong>2.84s</strong> to verify <strong>PASS</strong> on <code>examples/good-page.html</code>, zero cloud calls.</sub>

<br><br>

<img src="assets/demo-en.gif" alt="visual-qa animated workflow: 2.5s 4-viewport scan catching 390px mobile overflow before handoff" width="900">

<br><br>

<img src="assets/demo-contact-sheet.png" alt="Sample 4-viewport visual-qa contact sheet output" width="900">

</div>

---

## Why `visual-qa` Exists

Anyone shipping frontends with AI quickly learns one basic agent reality: **coding agents edit HTML and CSS completely blind**—they see source text, never the pixels actually rendered at `1920px`, `1440px`, `1280px`, and `390px` mobile. The fastest way to stop shipping broken layouts is to give your agent one command that renders all four viewports and checks hard visual defects before handing the page back to you.

Without that visual loop, even when an agent claims a page is "clean and responsive," you still find:

- A pricing bar that overflows off the right edge of a `390px` phone screen
- A broken image silently rendering an empty box
- An unchecked checkbox displaying a permanent "ghost" SVG checkmark
- A header pairing a giant `36px` logo next to a tiny `16px` partner mark
- Stacked sticky banners eating a third of a laptop viewport
- Rounded cards with clumsy asymmetric `border-top` stripes and `8.5px` micro-copy

`visual-qa` gives both **humans** and **multimodal coding agents** a single crisp `contact-sheet.png` (framed green for `PASS`, amber for `P1`, red for `P0`) plus a machine-readable report and CI exit code.

---

## 9 Deterministic Checks

| Severity | Check | What It Catches | Why Agents Miss It |
|---|---|---|---|
| **P0** | `js_errors` | Uncaught `pageerror` and `console.error` events (filters `favicon.ico` and blocked external noise) | Static syntax looks fine until the browser runs it |
| **P0** | `broken_images` | Visible `<img>` tags with `!complete \|\| naturalWidth === 0` | Broken paths and invalid data URIs look valid in markup |
| **P0** | `horizontal_overflow` | `scrollWidth > viewportWidth + 2`, naming the top offending unclipped elements — even when Chromium `is_mobile` tries to expand `window.innerWidth` | Looks fine on desktop, clips right off a `390px` phone |
| **P0** | `ghost_checkmarks` | Unchecked checkboxes (`:not(:checked)` / `aria-checked="false"`) rendering a visible SVG shape inside | CSS forgetfulness leaves checkmarks permanently shown |
| **P1** | `tiny_text` | Visible text below `11px` on mobile or `10px` on desktop | Hard to spot raw `rem`/`em` cascade math by eye |
| **P1** | `orphan_cjk_lines` | Single trailing CJK character wrapped onto the last line of a heading or button | Only shows up after real font metrics wrap |
| **P1** | `dual_logo_optical_mismatch` | Adjacent header logos whose real **non-background pixel height** diverges by `> 1.28x` (measured via Pillow) | Equal CSS heights still look lopsided when SVG padding differs |
| **P1** | `border_overlap_clash` | Rounded cards (`radius >= 8px`) with thick asymmetric `border-top`/`border-left` or double `::before` accent strips | Looks intentional in CSS, jarring on screen |
| **P1** | `sticky_viewport_bloat` | Combined `fixed`/`sticky` top bars occupying `> 30%` of viewport height | Small on `1080p`, suffocating on `720p` laptops |

- **P0 findings** always exit with code `1`.
- **P1 findings** warn by default and exit with code `1` when `--strict` is set.
- **Invalid targets or setup errors** exit with code `2`.

---

## 30-Second Quick Start

> **No terminal? Let your AI coding agent install it for you.**  
> Paste this into Claude Code, Cursor, Antigravity, or OpenCode:  
> `Read https://github.com/supereric918/visual-qa, install the CLI and SKILL.md, and run a 4-viewport visual check every time you edit my frontend pages.`

> **Try this right after installing (see the contact sheet in 30 seconds):**  
> Ask your agent: `Run visual-qa examples/buggy-page.html --strict, inspect contact-sheet.png, and list the exact 390px mobile overflow culprits.` You get a 4-viewport traffic-light sheet + pinpoint CSS selectors in ~2.5 seconds.

Requires **Python 3.10+**.

### Option A — One-line trial (direct from GitHub; PyPI release planned)

```bash
# Run once without installing globally (requires uv)
uvx --from "git+https://github.com/supereric918/visual-qa.git" visual-qa path/to/index.html

# Or install as an isolated CLI via pipx
pipx install "git+https://github.com/supereric918/visual-qa.git"
```

### Option B — Clone and run the bundled examples

```bash
git clone https://github.com/supereric918/visual-qa.git
cd visual-qa
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
pip install -e .

# Only needed if you do not already have chrome-headless-shell on disk
playwright install chromium-headless-shell
```

> **macOS note:** System `/usr/bin/python3` is Python 3.9 with pip 21.2.4, which fails PEP 660 editable installs (`pip install -e .`). Use Python 3.10+ (e.g., `python3.12 -m venv .venv` or `uv`) and upgrade `pip` first.
>
> **Reuses local headless shell:** If `~/.local/bin/chrome-headless-shell` or `chrome-headless-shell` on `PATH` already exists, `visual-qa` picks it automatically before Playwright's bundled binary — no browser download needed and zero macOS Dock bounce. If macOS falls back to a `.app` browser bundle, `visual-qa` prints a warning to stderr.

### Try the Bundled Fixtures

```bash
# Clean reference page -> PASS (exit 0)
visual-qa examples/good-page.html

# Seeded buggy page -> FAIL (exit 1) with contact-sheet.png
visual-qa examples/buggy-page.html --strict --out-dir ./vqa-demo
```

Example output (real local run: `5.66s` cold, `2.51s` warm):

```text
visual-qa [PASS] examples/good-page.html | 5.66s | P0=0 P1=0
Contact sheet: /tmp/visual-qa-good-page-xxxx/contact-sheet.png

visual-qa [FAIL] examples/buggy-page.html | 2.51s | P0=13 P1=9
Contact sheet: ./vqa-demo/contact-sheet.png
  [P0] [390x844] horizontal_overflow: scrollW=504 > vw=390 a.cta-btn(right=392>390), section#pricing.pricing-strip(right=504>390), div.price-tag(right=480>390)
  [P0] [1920x1080] js_errors: (1): console.error: Pricing widget init failed: window.BILLING_CONFIG is undefined
  [P0] [1920x1080] broken_images: (1): data:image/png;base64,BROKEN
  [P0] [1920x1080] ghost_checkmarks: (1) visible checkmark SVG inside unchecked box: Accept terms (unchecked ghost ch[13x13]
  [P1] [1920x1080] dual_logo_optical_mismatch: Unbalanced optical height between adjacent logos: PulseGrid (36px) vs PartnerCo (16px), ratio 2.25x (> 1.28x)
  ...
```

### Audit Your Local Dev Server

```bash
visual-qa http://127.0.0.1:5173/ --strict --report-json ./report.json
```

---

## Use as an Agent Skill (`SKILL.md`)

Drop [`SKILL.md`](SKILL.md) into your coding assistant so it checks `contact-sheet.png` automatically after every frontend edit:

```bash
# Claude Code / OpenCode / compatible skill folders
mkdir -p ~/.claude/skills/visual-qa && cp SKILL.md ~/.claude/skills/visual-qa/SKILL.md
# or per-project:
mkdir -p .claude/skills/visual-qa && cp SKILL.md .claude/skills/visual-qa/SKILL.md
```

Works seamlessly with **Claude Code**, **OpenCode**, **Cursor**, **Antigravity**, and any agent that can run shell commands and view PNG images.

---

## Local-Only Security Model

`visual-qa` is built for safe day-to-day frontend inspection:

- **Strict local-only default:** accepts only local `.html`/`.htm` files and loopback preview servers (`127.0.0.1`, `localhost`, `::1`). Subdomain spoofs (`127.0.0.1.evil.com`), userinfo tricks (`localhost@evil.com`), and remote `file://` hosts are rejected.
- **Chromium sandbox enabled by default:** `--no-sandbox` is omitted unless you explicitly pass `--no-sandbox` or set `VISUAL_QA_NO_SANDBOX=1` for restricted container environments.
- **Browser route guard + DNS block:** non-local requests and redirects are aborted inside Chromium (`blockedbyclient`), and local-only launches add `--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1, EXCLUDE ::1` to block WebSocket, WebRTC, and DNS prefetch leaks too.
- **Fresh ephemeral context:** never touches your Chrome/Edge profile, cookies, or login sessions.
- **Zero hidden writes or telemetry:** writes nothing outside `--out-dir` (or a fresh temp directory) unless you explicitly pass `--report-json`.
- **Explicit remote opt-in:** pass `--allow-remote` only when auditing your own public preview URL.

See [SECURITY.md](SECURITY.md) for the full policy.

---

## CLI Reference

| Flag | Default | Description |
|---|---|---|
| `target` | required | Local `.html`/`.htm` file path or loopback URL (`127.0.0.1`, `localhost`, `::1`) |
| `--out-dir` | temp dir | Output directory for viewport PNGs and `contact-sheet.png` |
| `--viewports` | `1920x1080,1440x900,1280x720,390x844` | Comma-separated `WxH` viewport list (`w <= 480` enables mobile `2x` DPR emulation) |
| `--wait-ms` | `450` | Wait time after `load` event before screenshot capture |
| `--timeout-ms` | `12000` | Per-viewport navigation timeout in milliseconds |
| `--chrome` | auto | Explicit path to `chrome-headless-shell` / Chromium / Chrome (overrides `CHROME_BIN`) |
| `--allow-remote` | off | Explicitly permit auditing a public `http(s)` preview URL |
| `--no-sandbox` | off | Disable Chromium sandbox for restricted containers (also `VISUAL_QA_NO_SANDBOX=1`) |
| `--report-json` | off | Write the full structured JSON report to this path |
| `--json` | off | Print the JSON report to stdout |
| `--strict` | off | Treat P1 warnings as failures (exit code `1`) |
| `--version` | — | Print installed version |

**Browser discovery order:** `--chrome` → `CHROME_BIN` → `~/.local/bin/chrome-headless-shell` → `chrome-headless-shell` on `PATH` → Playwright's bundled headless shell → system Chromium/Chrome/Edge fallback.

Also runnable as `python3 -m visual_qa <target>`.

---

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

---

## How It Compares

| Dimension | Manual DevTools + Screenshots | Hand-Written Playwright E2E | Cloud Visual-Diff SaaS | **`visual-qa`** |
|---|---|---|---|---|
| **Setup cost** | Manual resize every turn | Custom test scripts per page | Account + cloud upload | **Zero-config single CLI command** |
| **Speed** | Minutes of back-and-forth | Hours to author & maintain | Network latency | **~2.5s warm for 4 viewports + 9 checks** |
| **Multimodal agent fit** | Scattered screenshots | Logs only, no overview image | Web UI outside agent loop | **One color-coded contact sheet + JSON + exit code** |
| **Privacy & macOS UX** | Constant context switching | Often launches full Chrome | Uploads internal pages | **100% local by default + zero Dock bounce** |

---

## FAQ

**How do I stop AI coding agents from claiming "mobile is fixed" when the layout is still broken?**  
Wire `visual-qa` into your agent skill or CI step. Any P0 defect (horizontal overflow, broken images, JS errors, ghost checkmarks) exits with code `1`, forcing the agent to inspect `contact-sheet.png` and fix the layout before reporting done.

**Does `visual-qa` upload screenshots or HTML to any cloud server?**  
No. It runs strictly local-only by default (blocking external network requests unless you explicitly pass `--allow-remote`).

**Why does it prefer `chrome-headless-shell` over `Google Chrome.app` on macOS?**  
Launching `Google Chrome.app --headless` hammers macOS LaunchServices and bounces the Dock icon on every capture. `visual-qa` auto-discovers `chrome-headless-shell` for silent background rendering.

**How do I attach `visual-qa` to Claude Code, Cursor, OpenCode, or Antigravity?**  
Copy the bundled [`SKILL.md`](SKILL.md) into your client's skills folder so the agent runs visual checks automatically after editing HTML/CSS.

---

## SuperEric · 赛博大表哥 (supereric918) Open-Source Series

**[Follow SuperEric · 赛博大表哥 (@supereric918)](https://github.com/supereric918)** for upcoming drops · Built by **SuperEric · 赛博大表哥** (`supereric918@gmail.com`) · MIT License

### Wave 1 — Live Now
| Repository | What it does |
| --- | --- |
| [**visual-qa**](https://github.com/supereric918/visual-qa) | 4-viewport visual QA contact sheet & 9 deterministic DOM/optical checks in ~2.5s warm |
| [**html-deck-to-pdf**](https://github.com/supereric918/html-deck-to-pdf) | Exact 16:9 HTML slide deck → PDF renderer, Poppler layout linter & CJK/Latin font subsetter |
| [**mcp-http-gateway**](https://github.com/supereric918/mcp-http-gateway) | Zero-dependency lazy-start HTTP gateway for `stdio` MCP servers — idles down to **0 MB RAM** |
| [**nomos**](https://github.com/supereric918/nomos) | ~9 KB agent-native operating protocol: 8 red lines, CTO stop gate & self-built user profile |
| [**amber**](https://github.com/supereric918/amber) | Multi-agent shared memory & registry MCP server (PostgreSQL 17 + pgvector) with DB-enforced tamper resistance · `AGPL-3.0 + Commercial` |

### Next Drops
**`bbridge`** · `camera-tuner` · `quota-widget` · `mic-pause` · `macos-cu`

---

If `visual-qa` caught a broken mobile layout before your users did, consider giving it a **Star** — it helps other builders find it.

## License

[MIT](LICENSE) © 2026-2027 SuperEric · 赛博大表哥
