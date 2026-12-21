"""Publication-style 1200x627 LinkedIn research visual card generator.

Uses Pillow only (fast, zero browser dependencies, works identically on
GitHub Actions Ubuntu runners and Windows).
"""

from __future__ import annotations

import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


WIDTH = 1200
HEIGHT = 627

# Refined academic palettes: (bg_top, bg_bottom, accent, accent_soft, card_bg, border)
PILLAR_THEMES: dict[str, dict[str, tuple[int, int, int]]] = {
    "Agricultural Computer Vision": {
        "bg": (12, 24, 38),
        "accent": (20, 184, 166),        # Teal
        "pill_bg": (17, 58, 66),
        "pill_fg": (153, 246, 228),
        "box_bg": (20, 38, 56),
        "border": (45, 75, 102),
    },
    "Plant Breeding & Seed Quality": {
        "bg": (12, 28, 22),
        "accent": (52, 211, 153),        # Emerald
        "pill_bg": (20, 62, 46),
        "pill_fg": (167, 243, 208),
        "box_bg": (19, 44, 34),
        "border": (44, 86, 68),
    },
    "Reproducible AI Engineering": {
        "bg": (17, 20, 39),
        "accent": (129, 140, 248),       # Indigo
        "pill_bg": (38, 43, 88),
        "pill_fg": (199, 210, 254),
        "box_bg": (26, 31, 58),
        "border": (59, 68, 118),
    },
    "Research & Publications": {
        "bg": (29, 21, 30),
        "accent": (245, 158, 11),        # Warm Amber/Gold
        "pill_bg": (66, 45, 24),
        "pill_fg": (253, 230, 138),
        "box_bg": (43, 32, 44),
        "border": (88, 68, 86),
    },
}

DEFAULT_THEME = PILLAR_THEMES["Agricultural Computer Vision"]


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates_bold = [
        # Linux (GitHub Actions ubuntu-latest)
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
        # Windows
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/calibrib.ttf",
    ]
    candidates_regular = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibri.ttf",
    ]
    for path in (candidates_bold if bold else candidates_regular):
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    max_width: int,
    max_lines: int,
) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        trial = f"{current} {word}".strip()
        bbox = draw.textbbox((0, 0), trial, font=font)
        if bbox[2] - bbox[0] <= max_width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
            if len(lines) >= max_lines:
                break
    if current and len(lines) < max_lines:
        lines.append(current)

    # Add ellipsis cleanly if text was clipped
    joined = " ".join(lines)
    if len(joined) < len(text.strip()) and lines:
        last = lines[-1]
        while last and draw.textbbox((0, 0), last + "...", font=font)[2] > max_width:
            last = " ".join(last.split()[:-1]) if " " in last else last[:-1]
        lines[-1] = (last.rstrip(".,;:- ") + "...") if last else "..."
    return lines


def generate_research_card(
    topic: dict,
    angle_idx: int,
    author: dict,
    output_path: Path,
) -> Path:
    """Render a crisp 1200x627 publication-style visual card for LinkedIn."""
    pillar = topic.get("pillar", "Agricultural Computer Vision")
    theme = PILLAR_THEMES.get(pillar, DEFAULT_THEME)

    img = Image.new("RGB", (WIDTH, HEIGHT), theme["bg"])
    draw = ImageDraw.Draw(img)

    # Subtle scientific dot-grid texture on the right third
    dot_color = tuple(min(255, c + 16) for c in theme["bg"])
    for x in range(740, WIDTH - 20, 28):
        for y in range(28, HEIGHT - 70, 28):
            draw.ellipse((x, y, x + 2, y + 2), fill=dot_color)

    # Top accent bar
    draw.rectangle((0, 0, WIDTH, 8), fill=theme["accent"])

    # Outer subtle frame
    draw.rounded_rectangle(
        (28, 28, WIDTH - 28, HEIGHT - 28),
        radius=20,
        outline=theme["border"],
        width=2,
    )

    # Fonts
    f_pill = _load_font(18, bold=True)
    f_tag = _load_font(17, bold=False)
    f_title = _load_font(38, bold=True)
    f_angle = _load_font(22, bold=False)
    f_label = _load_font(16, bold=True)
    f_metric = _load_font(22, bold=True)
    f_footer_bold = _load_font(20, bold=True)
    f_footer = _load_font(18, bold=False)

    # Pillar pill badge (top-left)
    pill_text = pillar.upper()
    pb = draw.textbbox((0, 0), pill_text, font=f_pill)
    pill_w = (pb[2] - pb[0]) + 34
    pill_h = 38
    px, py = 64, 58
    draw.rounded_rectangle((px, py, px + pill_w, py + pill_h), radius=19, fill=theme["pill_bg"])
    draw.text((px + 17, py + 8), pill_text, font=f_pill, fill=theme["pill_fg"])

    # Top-right tag
    tag_text = "RESEARCH & APPLIED AI NOTE"
    tb = draw.textbbox((0, 0), tag_text, font=f_tag)
    draw.text((WIDTH - 64 - (tb[2] - tb[0]), py + 9), tag_text, font=f_tag, fill=(148, 163, 184))

    # Main Title (up to 2 crisp lines)
    title_lines = _wrap_text(draw, topic["title"], f_title, max_width=WIDTH - 128, max_lines=2)
    y_cursor = 122
    for line in title_lines:
        draw.text((64, y_cursor), line, font=f_title, fill=(248, 250, 252))
        y_cursor += 50

    # Angle subtitle (up to 2 lines)
    y_cursor += 10
    angle_text = topic["angles"][angle_idx]
    angle_lines = _wrap_text(draw, angle_text, f_angle, max_width=WIDTH - 128, max_lines=2)
    for line in angle_lines:
        draw.text((64, y_cursor), line, font=f_angle, fill=(203, 213, 225))
        y_cursor += 32

    # Highlighted Verified Metrics Box
    box_top = max(y_cursor + 24, 326)
    box_bottom = 514
    draw.rounded_rectangle(
        (64, box_top, WIDTH - 64, box_bottom),
        radius=14,
        fill=theme["box_bg"],
        outline=theme["border"],
        width=1,
    )
    # Left accent stripe inside box
    draw.rounded_rectangle(
        (64, box_top, 74, box_bottom),
        radius=6,
        fill=theme["accent"],
    )

    draw.text((96, box_top + 18), "KEY VERIFIED OUTCOME", font=f_label, fill=theme["accent"])

    metric_lines = _wrap_text(draw, topic["metrics"], f_metric, max_width=WIDTH - 190, max_lines=3)
    my = box_top + 48
    for line in metric_lines:
        draw.text((96, my), line, font=f_metric, fill=(241, 245, 249))
        my += 34

    # Footer divider + author attribution
    draw.line((64, 540, WIDTH - 64, 540), fill=theme["border"], width=1)
    author_name = author.get("name", "Iffat Nazir")
    draw.text((64, 558), author_name, font=f_footer_bold, fill=(248, 250, 252))
    name_w = draw.textbbox((0, 0), author_name, font=f_footer_bold)[2]
    draw.text(
        (64 + name_w + 16, 560),
        "|  Plant Breeding, Genetics & Agricultural AI",
        font=f_footer,
        fill=(148, 163, 184),
    )

    link_label = (topic.get("link") or author.get("github") or "github.com/iffat336").replace("https://", "")
    if len(link_label) > 42:
        link_label = "github.com/iffat336"
    lb = draw.textbbox((0, 0), link_label, font=f_footer)
    draw.text((WIDTH - 64 - (lb[2] - lb[0]), 560), link_label, font=f_footer, fill=theme["pill_fg"])

    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, format="PNG", optimize=True)
    return output_path
