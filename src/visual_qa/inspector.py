"""Viewport parsing, DOM inspection script, optical logo check, and finding aggregation."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .models import SEVERITY_P0, SEVERITY_P1, Finding, Viewport

DEFAULT_VIEWPORTS = "1920x1080,1440x900,1280x720,390x844"
_VIEWPORT_RE = re.compile(r"^(\d{3,4})x(\d{3,4})$")
_MIN_DIM = 100
_MAX_DIM = 7680

# Runs inside the browser page and returns structured DOM/layout metrics for 8 of
# the 9 checks (js_errors are captured via Playwright page events; headerLogos
# feed the Pillow-based dual_logo_optical_mismatch check).
DOM_INSPECT_JS = r"""
(opts) => {
  const isMobile = typeof opts === 'object' && opts !== null ? Boolean(opts.isMobile) : Boolean(opts);
  const expectedVw = (typeof opts === 'object' && opts !== null && opts.expectedWidth) ? Number(opts.expectedWidth) : window.innerWidth;
  // On is_mobile=true, Chromium may expand window.innerWidth to match overflowing content.
  // Compare against the requested viewport width so mobile horizontal overflow is never masked.
  const vw = Math.min(window.innerWidth, expectedVw || window.innerWidth);
  const docEl = document.documentElement;
  const scrollW = Math.max(window.innerWidth, docEl.scrollWidth, document.body ? document.body.scrollWidth : 0);

  // 1. broken_images
  const brokenImages = [];
  for (const img of document.querySelectorAll('img')) {
    const src = (img.getAttribute('src') || '').trim();
    if (!src) continue;
    const rect = img.getBoundingClientRect();
    const cs = getComputedStyle(img);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    if (!img.complete || img.naturalWidth === 0) {
      brokenImages.push({
        src: src.slice(0, 120),
        alt: (img.getAttribute('alt') || '').slice(0, 40),
        w: Math.round(rect.width),
        h: Math.round(rect.height),
      });
    }
  }

  // 2. horizontal_overflow
  const overflowEls = [];
  if (scrollW > vw + 2) {
    const all = document.querySelectorAll('body *');
    for (const el of all) {
      if (overflowEls.length >= 3) break;
      const cs = getComputedStyle(el);
      if (cs.display === 'none' || cs.visibility === 'hidden') continue;
      const r = el.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0) continue;
      if (r.right > vw + 2) {
        let clipped = false;
        let p = el.parentElement;
        while (p && p !== document.body && p !== docEl) {
          const pcs = getComputedStyle(p);
          if (['hidden', 'clip', 'auto', 'scroll'].includes(pcs.overflowX)) {
            if (p.getBoundingClientRect().right <= vw + 2) {
              clipped = true;
              break;
            }
          }
          p = p.parentElement;
        }
        if (!clipped) {
          const id = el.id ? '#' + el.id : '';
          const cls = (typeof el.className === 'string' && el.className.trim())
            ? '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.')
            : '';
          overflowEls.push({
            selector: el.tagName.toLowerCase() + id + cls,
            right: Math.round(r.right),
            vw,
          });
        }
      }
    }
  }

  // 3. ghost_checkmarks (visible SVG checkmarks inside unchecked checkboxes)
  const ghostCheckmarks = [];
  const isTransparent = (v) => !v || v === 'none' || v === 'transparent' || v === 'rgba(0, 0, 0, 0)';
  const uncheckedNodes = new Set();
  for (const inp of document.querySelectorAll('input[type="checkbox"]:not(:checked)')) {
    const wrap = inp.closest('label, .chk-item, .checkbox, [class*="check"]') || inp.parentElement;
    if (wrap) uncheckedNodes.add(wrap);
  }
  for (const el of document.querySelectorAll('[role="checkbox"][aria-checked="false"], .chk-item:not(.active):not(.checked):not(.selected):not(.is-active):not(.on)')) {
    uncheckedNodes.add(el);
  }
  for (const host of uncheckedNodes) {
    if (ghostCheckmarks.length >= 5) break;
    const hcs = getComputedStyle(host);
    if (hcs.display === 'none' || hcs.visibility === 'hidden') continue;
    for (const svg of host.querySelectorAll('svg')) {
      const scs = getComputedStyle(svg);
      if (scs.display === 'none' || scs.visibility === 'hidden' || parseFloat(scs.opacity || '1') <= 0.05) continue;
      const sr = svg.getBoundingClientRect();
      if (sr.width < 6 || sr.height < 6) continue;
      let visibleShape = false;
      for (const sh of svg.querySelectorAll('path, polyline, polygon, line, circle, rect')) {
        const gcs = getComputedStyle(sh);
        if (gcs.display === 'none' || gcs.visibility === 'hidden' || parseFloat(gcs.opacity || '1') <= 0.05) continue;
        if (!isTransparent(gcs.stroke) || !isTransparent(gcs.fill)) {
          visibleShape = true;
          break;
        }
      }
      if (visibleShape) {
        ghostCheckmarks.push({
          text: (host.innerText || '').trim().slice(0, 32),
          svgSize: `${Math.round(sr.width)}x${Math.round(sr.height)}`,
        });
        break;
      }
    }
  }

  // 4. tiny_text
  const tinyTexts = [];
  const minPx = isMobile ? 11 : 10;
  const skipTags = new Set(['SCRIPT', 'STYLE', 'NOSCRIPT', 'SUP', 'SUB', 'SVG', 'TITLE', 'META', 'LINK']);
  const walker = document.createTreeWalker(document.body || docEl, NodeFilter.SHOW_TEXT);
  let node;
  while ((node = walker.nextNode())) {
    if (tinyTexts.length >= 5) break;
    const txt = (node.nodeValue || '').trim();
    if (!txt) continue;
    const el = node.parentElement;
    if (!el || skipTags.has(el.tagName) || el.closest('svg, .sr-only, [aria-hidden="true"]')) continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity || '1') <= 0.05) continue;
    const r = el.getBoundingClientRect();
    if (r.width <= 1 || r.height <= 1) continue;
    const fs = parseFloat(cs.fontSize || '14');
    if (fs > 0 && fs < minPx) {
      tinyTexts.push({ fontSize: Number(fs.toFixed(1)), sample: txt.slice(0, 28) });
    }
  }

  // 5. orphan_cjk_lines (single trailing CJK character on the last wrapped line)
  const orphanCjk = [];
  const cjkRe = /[\u4e00-\u9fff]/;
  for (const el of document.querySelectorAll('h1, h2, h3, button, .btn, [class*="title"]')) {
    if (orphanCjk.length >= 5) break;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    const r = el.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) continue;
    const textNodes = [];
    for (const ch of el.childNodes) {
      if (ch.nodeType === Node.TEXT_NODE && (ch.nodeValue || '').trim()) textNodes.push(ch);
    }
    if (textNodes.length !== 1) continue;
    const tn = textNodes[0];
    const s = tn.nodeValue;
    const trimmed = s.trim();
    if (trimmed.length < 4 || !cjkRe.test(trimmed)) continue;
    const lineBuckets = [];
    const range = document.createRange();
    for (let i = 0; i < s.length; i++) {
      if (/\s/.test(s[i])) continue;
      range.setStart(tn, i);
      range.setEnd(tn, i + 1);
      const cr = range.getBoundingClientRect();
      if (cr.width <= 0 || cr.height <= 0) continue;
      let bucket = lineBuckets.find((b) => Math.abs(b.top - cr.top) <= 6);
      if (!bucket) {
        bucket = { top: cr.top, chars: [] };
        lineBuckets.push(bucket);
      }
      bucket.chars.push(s[i]);
    }
    if (lineBuckets.length >= 2) {
      lineBuckets.sort((a, b) => a.top - b.top);
      const lastChars = lineBuckets[lineBuckets.length - 1].chars.join('');
      if (lastChars.length === 1 && cjkRe.test(lastChars)) {
        orphanCjk.push({ text: trimmed.slice(0, 32), orphan: lastChars });
      }
    }
  }

  // 6. header_logos (consumed by Pillow optical active height comparison)
  const headerLogos = [];
  const logoSelectors = 'header img, nav img, [class*="header"] img, [class*="topbar"] img, [class*="brand"] img, [class*="logo"] img';
  const seenImg = new Set();
  for (const img of document.querySelectorAll(logoSelectors)) {
    if (seenImg.has(img)) continue;
    seenImg.add(img);
    const cs = getComputedStyle(img);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity || '1') <= 0.05) continue;
    if (!img.complete || img.naturalWidth === 0) continue;
    const r = img.getBoundingClientRect();
    if (r.top < -5 || r.top > 180 || r.width < 18 || r.width > 380 || r.height < 12 || r.height > 140) continue;
    const rawSrc = img.getAttribute('src') || '';
    const displaySrc = rawSrc.startsWith('data:')
      ? (img.getAttribute('alt') || 'inline-svg').slice(0, 40)
      : rawSrc.split('/').pop().slice(0, 40);
    headerLogos.push({
      src: displaySrc,
      alt: (img.getAttribute('alt') || '').slice(0, 30),
      x: r.left,
      y: r.top,
      w: r.width,
      h: r.height,
    });
  }

  // 7. border_overlap_clash (rounded cards with asymmetric borders or double top strip)
  const borderClashes = [];
  const isTransparentCol = (col) => !col || col === 'transparent' || col === 'rgba(0, 0, 0, 0)';
  const visBorderW = (style, color, widthStr) => {
    if (!style || style === 'none' || style === 'hidden' || isTransparentCol(color)) return 0;
    return parseFloat(widthStr || '0');
  };
  const cardSel = 'article, [class*="card"], [class*="panel"], [class*="box"], [class*="strip"], [class*="summary"]';
  for (const el of document.querySelectorAll(cardSel)) {
    if (borderClashes.length >= 5) break;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity || '1') <= 0.05) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 140 || r.height < 56 || r.right <= 0 || r.left >= vw) continue;
    const radTL = parseFloat(cs.borderTopLeftRadius || '0');
    if (radTL < 8) continue;
    const btW = visBorderW(cs.borderTopStyle, cs.borderTopColor, cs.borderTopWidth);
    const blW = visBorderW(cs.borderLeftStyle, cs.borderLeftColor, cs.borderLeftWidth);
    const brW = visBorderW(cs.borderRightStyle, cs.borderRightColor, cs.borderRightWidth);
    const bbW = visBorderW(cs.borderBottomStyle, cs.borderBottomColor, cs.borderBottomWidth);
    const bef = getComputedStyle(el, '::before');
    const befH = bef ? parseFloat(bef.height || '0') : 0;
    const befW = bef ? parseFloat(bef.width || '0') : 0;
    const befTop = bef ? parseFloat(bef.top || '999') : 999;
    const befOp = bef ? parseFloat(bef.opacity || '1') : 0;
    const hasBefStrip = (
      bef && bef.content && bef.content !== 'none' && bef.content !== 'normal' &&
      bef.display !== 'none' && bef.visibility !== 'hidden' && befOp > 0.05 &&
      bef.position === 'absolute' &&
      befH >= 1.5 && befH <= 8 && befW >= r.width * 0.4 &&
      befTop >= -2 && befTop <= 4 &&
      ((bef.backgroundImage && bef.backgroundImage !== 'none') || !isTransparentCol(bef.backgroundColor))
    );
    const idCls = (el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (typeof el.className === 'string' && el.className.trim() ? '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.') : '')).slice(0, 60);
    if (btW >= 2.5 && hasBefStrip) {
      borderClashes.push({ selector: idCls, kind: 'border-top+before-strip', detail: `bt=${btW}px+before(${bef.height})` });
    } else if (btW >= 2.5 && blW >= 0.5 && btW - blW >= 1.5 && Math.abs(blW - brW) < 0.5) {
      borderClashes.push({ selector: idCls, kind: 'rounded-asymmetric-top', detail: `rad=${radTL}px bt=${btW}px bl=${blW}px` });
    } else if (blW >= 2.5 && btW >= 0.5 && blW - btW >= 1.5 && Math.abs(btW - bbW) < 0.5) {
      borderClashes.push({ selector: idCls, kind: 'rounded-asymmetric-left', detail: `rad=${radTL}px bl=${blW}px bt=${btW}px` });
    }
  }

  // 8. sticky_viewport_bloat (top fixed/sticky bars consuming > 30% of viewport height)
  const vh = window.innerHeight || 1;
  const stickyIntervals = [];
  for (const el of document.querySelectorAll('header, nav, [class*="nav"], [class*="sticky"], [class*="promo"], [class*="bar"]')) {
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity || '1') <= 0.05) continue;
    if (cs.position !== 'fixed' && cs.position !== 'sticky') continue;
    if (cs.position === 'sticky' && cs.top === 'auto') continue;
    const r = el.getBoundingClientRect();
    if (r.right <= 0 || r.left >= vw) continue;
    if (r.width < vw * 0.55 || r.height < 24 || r.height > vh * 0.85) continue;
    if (r.top < -2 || r.top > vh * 0.55) continue;
    const t0 = Math.max(0, r.top);
    const b0 = Math.min(vh, r.bottom);
    if (b0 > t0) stickyIntervals.push([t0, b0]);
  }
  stickyIntervals.sort((a, b) => a[0] - b[0]);
  let stickyTotalH = 0;
  let curS = -1, curE = -1;
  for (const [s, e] of stickyIntervals) {
    if (curS < 0) { curS = s; curE = e; }
    else if (s <= curE) { curE = Math.max(curE, e); }
    else { stickyTotalH += (curE - curS); curS = s; curE = e; }
  }
  if (curS >= 0) stickyTotalH += (curE - curS);
  const stickyRatio = Number((stickyTotalH / vh).toFixed(3));

  return {
    vw,
    vh,
    scrollW,
    overflow: scrollW > vw + 2,
    overflowEls,
    brokenImages,
    ghostCheckmarks,
    tinyTexts,
    orphanCjk,
    headerLogos,
    borderClashes,
    stickyTotalH: Math.round(stickyTotalH),
    stickyRatio,
  };
}
"""


def parse_viewports(spec: str = DEFAULT_VIEWPORTS) -> List[Viewport]:
    """Parse a comma-separated viewport list such as ``1440x900,390x844``.

    Raises ``ValueError`` if any entry is malformed or out of bounds.
    """
    raw = (spec or DEFAULT_VIEWPORTS).strip()
    if not raw:
        raw = DEFAULT_VIEWPORTS

    viewports: List[Viewport] = []
    for token in raw.split(","):
        part = token.strip().lower()
        if not part:
            continue
        match = _VIEWPORT_RE.match(part)
        if not match:
            raise ValueError(
                f"Invalid viewport '{token.strip()}'. Expected format WxH (e.g. 1440x900)."
            )
        width, height = int(match.group(1)), int(match.group(2))
        if not (_MIN_DIM <= width <= _MAX_DIM and _MIN_DIM <= height <= _MAX_DIM):
            raise ValueError(
                f"Viewport '{part}' out of range (each dimension must be {_MIN_DIM}..{_MAX_DIM})."
            )
        viewports.append(Viewport(width=width, height=height))

    if not viewports:
        raise ValueError("No valid viewports provided.")
    return viewports


def optical_active_height(
    image: Any,
    box: Dict[str, float],
    dpr: float = 1.0,
) -> int:
    """Measure the non-background foreground pixel height inside a logo box.

    Uses the median-like second-sorted sample from the four crop corners as the
    local background color, handling both opaque and transparent backgrounds.
    """
    iw, ih = image.size
    x0 = max(0, int(round(box["x"] * dpr)))
    y0 = max(0, int(round(box["y"] * dpr)))
    x1 = min(iw, int(round((box["x"] + box["w"]) * dpr)))
    y1 = min(ih, int(round((box["y"] + box["h"]) * dpr)))
    if x1 - x0 < 4 or y1 - y0 < 4:
        return 0

    crop = image.crop((x0, y0, x1, y1)).convert("RGBA")
    cw, ch = crop.size
    px = crop.load()
    corners = [px[0, 0], px[cw - 1, 0], px[0, ch - 1], px[cw - 1, ch - 1]]
    bg_r = sorted(c[0] for c in corners)[1]
    bg_g = sorted(c[1] for c in corners)[1]
    bg_b = sorted(c[2] for c in corners)[1]
    bg_a = sorted(c[3] for c in corners)[1]

    top_row = None
    bot_row = None
    for yy in range(ch):
        row_hit = False
        for xx in range(cw):
            r, g, b, a = px[xx, yy]
            if bg_a < 20:
                if a > 25:
                    row_hit = True
                    break
            elif max(abs(r - bg_r), abs(g - bg_g), abs(b - bg_b)) > 18:
                row_hit = True
                break
        if row_hit:
            if top_row is None:
                top_row = yy
            bot_row = yy

    if top_row is None or bot_row is None:
        return 0
    return bot_row - top_row + 1


def detect_dual_logo_mismatch(
    shot_path: Path,
    header_logos: List[Dict[str, Any]],
    dpr: float = 1.0,
    max_ratio: float = 1.28,
) -> List[str]:
    """Flag adjacent header logos whose optical foreground heights diverge."""
    if len(header_logos) < 2:
        return []

    from PIL import Image

    with Image.open(shot_path) as image:
        scored: List[Tuple[Dict[str, Any], int]] = []
        for logo in header_logos:
            opt_h = optical_active_height(image, logo, dpr=dpr)
            if opt_h >= 6:
                scored.append((logo, opt_h))

    scored.sort(key=lambda item: item[0]["x"])
    findings: List[str] = []
    for idx in range(len(scored) - 1):
        first, h_first = scored[idx]
        second, h_second = scored[idx + 1]
        cy_first = first["y"] + first["h"] / 2.0
        cy_second = second["y"] + second["h"] / 2.0
        gap = second["x"] - (first["x"] + first["w"])
        if abs(cy_first - cy_second) < 24 and -10 <= gap < 180:
            ratio = max(h_first, h_second) / max(1, min(h_first, h_second))
            if ratio > max_ratio:
                name_a = first.get("src") or first.get("alt") or "logo-1"
                name_b = second.get("src") or second.get("alt") or "logo-2"
                findings.append(
                    f"Unbalanced optical height between adjacent logos: "
                    f"{name_a} ({h_first}px) vs {name_b} ({h_second}px), "
                    f"ratio {ratio:.2f}x (> {max_ratio:.2f}x)"
                )
    return findings


def aggregate_viewport_findings(
    viewport: Viewport,
    metrics: Dict[str, Any],
    js_errors: List[str],
) -> Tuple[List[Finding], List[Finding]]:
    """Convert raw JS errors and DOM metrics into P0 and P1 findings."""
    label = viewport.label
    p0: List[Finding] = []
    p1: List[Finding] = []

    if js_errors:
        p0.append(
            Finding(
                severity=SEVERITY_P0,
                check="js_errors",
                viewport=label,
                message=f"({len(js_errors)}): {'; '.join(js_errors[:2])}",
            )
        )

    broken = metrics.get("brokenImages") or []
    if broken:
        srcs = ", ".join(item["src"] for item in broken[:3])
        p0.append(
            Finding(
                severity=SEVERITY_P0,
                check="broken_images",
                viewport=label,
                message=f"({len(broken)}): {srcs}",
            )
        )

    if metrics.get("overflow"):
        els = ", ".join(
            f"{el['selector']}(right={el['right']}>{el['vw']})"
            for el in (metrics.get("overflowEls") or [])
        )
        detail = f"scrollW={metrics.get('scrollW')} > vw={metrics.get('vw')}"
        if els:
            detail = f"{detail} {els}"
        p0.append(
            Finding(
                severity=SEVERITY_P0,
                check="horizontal_overflow",
                viewport=label,
                message=detail,
            )
        )

    ghosts = metrics.get("ghostCheckmarks") or []
    if ghosts:
        items = ", ".join(
            f"{g.get('text') or '(checkbox)'}[{g['svgSize']}]" for g in ghosts[:3]
        )
        p0.append(
            Finding(
                severity=SEVERITY_P0,
                check="ghost_checkmarks",
                viewport=label,
                message=f"({len(ghosts)}) visible checkmark SVG inside unchecked box: {items}",
            )
        )

    tiny = metrics.get("tinyTexts") or []
    if tiny:
        samples = ", ".join(f"{t['fontSize']}px:'{t['sample']}'" for t in tiny[:2])
        p1.append(
            Finding(
                severity=SEVERITY_P1,
                check="tiny_text",
                viewport=label,
                message=f"({len(tiny)}): {samples}",
            )
        )

    orphans = metrics.get("orphanCjk") or []
    if orphans:
        samples = ", ".join(
            f"'{o['text']}'(orphan:'{o['orphan']}')" for o in orphans[:2]
        )
        p1.append(
            Finding(
                severity=SEVERITY_P1,
                check="orphan_cjk_lines",
                viewport=label,
                message=f"({len(orphans)}): {samples}",
            )
        )

    clashes = metrics.get("borderClashes") or []
    if clashes:
        samples = ", ".join(
            f"{c['selector']}[{c['kind']}:{c['detail']}]" for c in clashes[:2]
        )
        p1.append(
            Finding(
                severity=SEVERITY_P1,
                check="border_overlap_clash",
                viewport=label,
                message=f"({len(clashes)}): {samples}",
            )
        )

    sticky_ratio = float(metrics.get("stickyRatio") or 0)
    if sticky_ratio > 0.30:
        sticky_h = int(metrics.get("stickyTotalH") or 0)
        pct = round(sticky_ratio * 100, 1)
        p1.append(
            Finding(
                severity=SEVERITY_P1,
                check="sticky_viewport_bloat",
                viewport=label,
                message=f"sticky/fixed header bars consume {sticky_h}px ({pct}% of viewport > 30%)",
            )
        )

    return p0, p1
