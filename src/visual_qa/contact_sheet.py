"""2x2 (or Nx2) contact sheet composer with per-viewport status headers."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

BG_COLOR = (18, 22, 30)
HEADER_BG = (32, 41, 56)
LABEL_COLOR = (235, 241, 250)
BORDER_OK = (62, 118, 92)
BORDER_WARN = (180, 130, 48)
BORDER_FAIL = (190, 68, 68)
BORDER_NEUTRAL = (72, 88, 114)
BADGE_OK = (34, 197, 94)
BADGE_WARN = (245, 158, 11)
BADGE_FAIL = (239, 68, 68)


def _status_style(counts: Optional[Tuple[int, int]]) -> Tuple[str, Tuple[int, int, int], Tuple[int, int, int]]:
    if counts is None:
        return "", BORDER_NEUTRAL, LABEL_COLOR
    p0, p1 = counts
    if p0 > 0:
        text = f"P0:{p0}  P1:{p1}" if p1 > 0 else f"P0:{p0}"
        return text, BORDER_FAIL, BADGE_FAIL
    if p1 > 0:
        return f"P1:{p1}", BORDER_WARN, BADGE_WARN
    return "PASS", BORDER_OK, BADGE_OK


def build_contact_sheet(
    shot_records: Sequence[Tuple[str, Path]],
    out_path: Path,
    *,
    cell_width: int = 720,
    max_cell_height: int = 560,
    status_by_label: Optional[Dict[str, Tuple[int, int]]] = None,
) -> Optional[Path]:
    """Composite viewport screenshots into a single compact PNG contact sheet."""
    if not shot_records:
        return None

    from PIL import Image, ImageDraw

    header_h = 34
    pad = 16
    thumbs: List[Tuple[str, Image.Image, Optional[Tuple[int, int]]]] = []

    for label, path in shot_records:
        with Image.open(path) as raw:
            im = raw.convert("RGB")
        if im.height > im.width:
            # Fit portrait/mobile captures vertically so the whole screen stays visible
            # inside a clean dark matte cell instead of cropping off the lower fold.
            fit_scale = min(cell_width / float(im.width), max_cell_height / float(im.height))
            nw = max(1, int(round(im.width * fit_scale)))
            nh = max(120, int(round(im.height * fit_scale)))
            resized = im.resize((nw, nh), Image.Resampling.LANCZOS)
            slot = Image.new("RGB", (cell_width, max_cell_height), (24, 30, 42))
            offset_x = (cell_width - nw) // 2
            offset_y = (max_cell_height - nh) // 2
            slot.paste(resized, (offset_x, offset_y))
            frame_draw = ImageDraw.Draw(slot)
            frame_draw.rectangle(
                [offset_x - 1, offset_y - 1, offset_x + nw, offset_y + nh],
                outline=(72, 88, 114),
                width=1,
            )
            im = slot
        else:
            scale = cell_width / float(im.width)
            scaled_h = int(round(im.height * scale))
            if scaled_h > max_cell_height:
                crop_h = max(1, int(round(max_cell_height / scale)))
                im = im.crop((0, 0, im.width, min(im.height, crop_h)))
                target_h = max_cell_height
            else:
                target_h = max(120, scaled_h)
            im = im.resize((cell_width, target_h), Image.Resampling.LANCZOS)
        counts = status_by_label.get(label) if status_by_label else None
        thumbs.append((label, im, counts))

    cols = 2 if len(thumbs) > 1 else 1
    rows = (len(thumbs) + cols - 1) // cols
    row_heights: List[int] = []
    for row in range(rows):
        row_items = thumbs[row * cols : (row + 1) * cols]
        row_heights.append(max(img.height for _, img, _ in row_items) + header_h)

    total_w = cols * cell_width + (cols + 1) * pad
    total_h = sum(row_heights) + (rows + 1) * pad
    canvas = Image.new("RGB", (total_w, total_h), BG_COLOR)
    draw = ImageDraw.Draw(canvas)

    y_cursor = pad
    for row in range(rows):
        row_items = thumbs[row * cols : (row + 1) * cols]
        for col, (label, img, counts) in enumerate(row_items):
            x = pad + col * (cell_width + pad)
            badge_text, border_color, badge_color = _status_style(counts)

            draw.rectangle([x, y_cursor, x + cell_width, y_cursor + header_h], fill=HEADER_BG)
            draw.text((x + 12, y_cursor + 11), label, fill=LABEL_COLOR)

            if badge_text:
                bbox = draw.textbbox((0, 0), badge_text)
                tw = bbox[2] - bbox[0]
                dot_r = 4
                dot_x = x + cell_width - tw - 24
                dot_y = y_cursor + header_h // 2
                draw.ellipse(
                    [dot_x - dot_r, dot_y - dot_r, dot_x + dot_r, dot_y + dot_r],
                    fill=badge_color,
                )
                draw.text((x + cell_width - tw - 12, y_cursor + 11), badge_text, fill=badge_color)

            canvas.paste(img, (x, y_cursor + header_h))
            draw.rectangle(
                [x, y_cursor, x + cell_width - 1, y_cursor + header_h + img.height - 1],
                outline=border_color,
                width=2 if border_color != BORDER_NEUTRAL else 1,
            )
        y_cursor += row_heights[row] + pad

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, "PNG")
    return out_path
