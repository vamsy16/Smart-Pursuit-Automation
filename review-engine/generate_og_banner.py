#!/usr/bin/env python3
"""
Generate the Open Graph social preview banner for the Pydimamba Reading Hall
review page.

Output: review-engine/og-banner.png  (1200x630, RGB, PNG)

Design
------
  • warm amber -> white vertical gradient background
  • 5 large gold stars centred near the top (with a soft drop shadow)
  • bold dark-slate headline: "Rate Your Experience in 15 Seconds"
  • subtext: "Pydimamba Reading Hall · Quick Customer Feedback"

Everything is rendered at 2x and downsampled with LANCZOS, which keeps the
type and star edges crisp at the final 1200x630 size.

Usage
-----
    pip install Pillow
    python3 review-engine/generate_og_banner.py

Requires a font with true bold weights. The script tries a handful of
common paths (DejaVu is bundled on most Linux images) and falls back to
Pillow's default font with a warning.
"""

from __future__ import annotations

import math
import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ─────────────────────────────────────────────────────────────
# Canvas
# ─────────────────────────────────────────────────────────────
W, H = 1200, 630
S = 2  # supersample factor (renders at 2400x1260, then downsamples)

OUT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "og-banner.png")

# ─────────────────────────────────────────────────────────────
# Palette
# ─────────────────────────────────────────────────────────────
AMBER_TOP = (255, 201, 112)      # #FFC970  warm amber
AMBER_MID = (255, 231, 196)      # #FFE7C4
WHITE = (255, 255, 255)          # #FFFFFF

GOLD_TOP = (255, 209, 84)        # #FFD154
GOLD_BOTTOM = (224, 138, 10)     # #E08A0A
GOLD_SHADOW = (180, 110, 20)

SLATE_DARK = (15, 23, 42)        # #0F172A  headline
SLATE_SOFT = (71, 85, 105)       # #475569  subtext
AMBER_ACCENT = (245, 158, 11)    # #F59E0B  divider

# ─────────────────────────────────────────────────────────────
# Copy
# ─────────────────────────────────────────────────────────────
HEADLINE_LINES = ("Rate Your Experience", "in 15 Seconds")
SUBTEXT = "Pydimamba Reading Hall · Quick Customer Feedback"

# ─────────────────────────────────────────────────────────────
# Layout (values are in final 1200x630 pixel space)
# ─────────────────────────────────────────────────────────────
STAR_CY = 158
STAR_OUTER = 46
STAR_SPACING = 102

HEADLINE_Y = (306, 394)
HEADLINE_SIZE = 74
HEADLINE_MAX_W = 1000

DIVIDER_Y = 464
DIVIDER_W, DIVIDER_H = 132, 6

SUBTEXT_Y = 516
SUBTEXT_SIZE = 31
SUBTEXT_TRACKING = 1.2

FONT_CANDIDATES_BOLD = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "C:\\Windows\\Fonts\\arialbd.ttf",
]
FONT_CANDIDATES_REGULAR = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "/Library/Fonts/Arial.ttf",
    "C:\\Windows\\Fonts\\arial.ttf",
]


# ─────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────
def load_font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont:
    """Return the first loadable font at `size`, else Pillow's default."""
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    print(f"WARNING: no TrueType font found, using Pillow default at {size}px",
          file=sys.stderr)
    return ImageFont.load_default(size=size)


def lerp(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[float, float, float]:
    """Linear interpolate between two RGB colours."""
    return (
        a[0] + (b[0] - a[0]) * t,
        a[1] + (b[1] - a[1]) * t,
        a[2] + (b[2] - a[2]) * t,
    )


def gradient_color(t: float) -> tuple[float, float, float]:
    """Three-stop warm gradient: amber -> pale amber -> white."""
    t = max(0.0, min(1.0, t))
    if t < 0.45:
        return lerp(AMBER_TOP, AMBER_MID, t / 0.45)
    return lerp(AMBER_MID, WHITE, (t - 0.45) / 0.55)


def build_background() -> Image.Image:
    """1100x630*S vertical amber->white gradient, drawn row by row."""
    bg = Image.new("RGB", (W * S, H * S), WHITE)
    draw = ImageDraw.Draw(bg)

    for y in range(H * S):
        t = y / (H * S - 1)
        # Ease the transition so the amber holds a little longer up top.
        color = gradient_color(t ** 0.88)
        draw.line([(0, y), (W * S, y)], fill=tuple(int(c) for c in color))

    # Soft warm glow behind the stars so they sit in a pool of light.
    glow = Image.new("L", (W * S, H * S), 0)
    gd = ImageDraw.Draw(glow)
    cx, cy = W * S * 0.5, -40 * S
    radius = 900 * S / 2
    gd.ellipse([cx - radius, cy - radius * 0.62, cx + radius, cy + radius * 0.62], fill=255)
    glow = glow.filter(ImageFilter.GaussianBlur(120 * S / 2))
    glow = glow.point(lambda v: int(v * 0.55))
    bg.paste(Image.new("RGB", bg.size, (255, 236, 200)), (0, 0), glow)

    return bg


def star_points(cx: float, cy: float, outer: float, inner: float) -> list[tuple[float, float]]:
    """Ten vertices of a five-pointed star pointing straight up."""
    pts: list[tuple[float, float]] = []
    for i in range(10):
        r = outer if i % 2 == 0 else inner
        angle = -math.pi / 2 + i * math.pi / 5
        pts.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))
    return pts


def build_star_mask() -> Image.Image:
    """White star silhouettes on a transparent (L) canvas."""
    mask = Image.new("L", (W * S, H * S), 0)
    md = ImageDraw.Draw(mask)

    count = 5
    total_w = (count - 1) * STAR_SPACING
    start_x = (W - total_w) / 2
    inner = STAR_OUTER * 0.44

    for i in range(count):
        cx = (start_x + i * STAR_SPACING) * S
        cy = STAR_CY * S
        md.polygon(star_points(cx, cy, STAR_OUTER * S, inner * S), fill=255)
    return mask


def paint_stars(canvas: Image.Image) -> None:
    """Drop shadow, then gold gradient clipped to the star silhouettes."""
    mask = build_star_mask()

    # Soft shadow under the stars.
    shadow = mask.filter(ImageFilter.GaussianBlur(9 * S))
    shadow = shadow.point(lambda v: int(v * 0.32))
    shadow_layer = Image.new("L", canvas.size, 0)
    shadow_layer.paste(shadow, (0, 8 * S))
    canvas.paste(Image.new("RGB", canvas.size, GOLD_SHADOW), (0, 0), shadow_layer)

    # Gold gradient spanning the star band.
    gold = Image.new("RGB", canvas.size, GOLD_TOP)
    gd = ImageDraw.Draw(gold)
    top_y = (STAR_CY - STAR_OUTER) * S
    bottom_y = (STAR_CY + STAR_OUTER) * S
    for y in range(top_y, bottom_y + 1):
        t = (y - top_y) / max(1, (bottom_y - top_y))
        gd.line([(0, y), (canvas.size[0], y)], fill=tuple(int(c) for c in lerp(GOLD_TOP, GOLD_BOTTOM, t)))
    canvas.paste(gold, (0, 0), mask)


def draw_crisp_text(
    canvas: Image.Image,
    text: str,
    font: ImageFont.FreeTypeFont,
    center_y: float,
    fill: tuple[int, int, int],
) -> None:
    """Draw `text` centred horizontally with its optical middle at center_y."""
    draw = ImageDraw.Draw(canvas)
    draw.text((W * S / 2, center_y * S), text, font=font, fill=fill, anchor="mm")


def draw_tracked_text(
    canvas: Image.Image,
    text: str,
    font: ImageFont.FreeTypeFont,
    center_y: float,
    fill: tuple[int, int, int],
    tracking: float,
) -> None:
    """Draw letter-spaced text, centred horizontally."""
    draw = ImageDraw.Draw(canvas)
    widths = [draw.textlength(ch, font=font) for ch in text]
    total = sum(widths) + tracking * S * (len(text) - 1)
    x = W * S / 2 - total / 2

    for ch, w in zip(text, widths):
        draw.text((x, center_y * S), ch, font=font, fill=fill, anchor="lm")
        x += w + tracking * S


def fit_headline_font(size: int) -> ImageFont.FreeTypeFont:
    """Shrink the headline font until both lines fit inside HEADLINE_MAX_W."""
    probe = load_font(FONT_CANDIDATES_BOLD, size * S)
    scratch = ImageDraw.Draw(Image.new("RGB", (10, 10)))

    while size > 32:
        widest = max(scratch.textlength(line, font=probe) for line in HEADLINE_LINES)
        if widest <= HEADLINE_MAX_W * S:
            break
        size -= 2
        probe = load_font(FONT_CANDIDATES_BOLD, size * S)
    return probe


# ─────────────────────────────────────────────────────────────
# Build
# ─────────────────────────────────────────────────────────────
def main() -> int:
    canvas = build_background()
    paint_stars(canvas)

    # Headline — bold, dark slate, two balanced lines.
    headline_size = HEADLINE_SIZE
    headline_font = fit_headline_font(headline_size)
    for line, y in zip(HEADLINE_LINES, HEADLINE_Y):
        draw_crisp_text(canvas, line, headline_font, y, SLATE_DARK)

    # Amber accent rule between headline and subtext.
    draw = ImageDraw.Draw(canvas)
    dx0 = (W / 2 - DIVIDER_W / 2) * S
    dx1 = (W / 2 + DIVIDER_W / 2) * S
    draw.rounded_rectangle(
        [dx0, (DIVIDER_Y - DIVIDER_H / 2) * S, dx1, (DIVIDER_Y + DIVIDER_H / 2) * S],
        radius=DIVIDER_H / 2 * S,
        fill=AMBER_ACCENT,
    )

    # Subtext.
    sub_font = load_font(FONT_CANDIDATES_REGULAR, SUBTEXT_SIZE * S)
    draw_tracked_text(canvas, SUBTEXT, sub_font, SUBTEXT_Y, SLATE_SOFT, SUBTEXT_TRACKING)

    # Downsample for crisp edges.
    final = canvas.resize((W, H), Image.LANCZOS).convert("RGB")
    final.save(OUT_PATH, format="PNG", optimize=True)

    size_kb = os.path.getsize(OUT_PATH) / 1024
    print(f"Wrote {OUT_PATH}  ({final.size[0]}x{final.size[1]}, {size_kb:.1f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
