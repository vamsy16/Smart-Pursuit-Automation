#!/usr/bin/env python3
"""
Build the Smart Pursuit Automation sales deck.

    Google_Review_Engine_Pitch_Deck.pdf   8 slides, 16:9 (13.333in x 7.5in)
    Google_Review_Engine_Pitch_Deck.pptx   editable source, same 8 slides

Everything is drawn with vectors — no raster images, no icon fonts — so the
PDF stays razor sharp at any zoom / print size.

Branding : Deep Slate #0F172A + Warm Gold #F59E0B
Typeface : Inter (regular / semibold / bold / extrabold), vendored in sales/fonts

Usage
-----
    pip install reportlab python-pptx
    python3 sales/build_deck.py                # builds both files
    python3 sales/build_deck.py --pdf-only
    python3 sales/build_deck.py --pptx-only

Fonts: Inter is SIL OFL 1.1 (https://github.com/rsms/inter). The .ttf files in
sales/fonts were decompressed from the `inter-ui` npm package with fontTools.
"""

from __future__ import annotations

import argparse
import math
import os
import sys

from reportlab.lib.colors import Color, HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as pdfcanvas

# ─────────────────────────────────────────────────────────────
# Canvas (16:9) — 960 x 540 pt == 13.333 x 7.5 in
# ─────────────────────────────────────────────────────────────
W, H = 960.0, 540.0
M = 64.0                      # side margin
CW = W - 2 * M                # content width = 832

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(HERE, "fonts")
PDF_PATH = os.path.join(HERE, "Google_Review_Engine_Pitch_Deck.pdf")
PPTX_PATH = os.path.join(HERE, "Google_Review_Engine_Pitch_Deck.pptx")

# ─────────────────────────────────────────────────────────────
# Palette
# ─────────────────────────────────────────────────────────────
SLATE = HexColor("#0F172A")
DARK = HexColor("#070C16")
CARD = HexColor("#141F36")
CARD_2 = HexColor("#18243E")
LINE = HexColor("#26324B")
GOLD = HexColor("#F59E0B")
GOLD_LT = HexColor("#FBBF24")
GOLD_DK = HexColor("#B45309")
WHITE = HexColor("#FFFFFF")
CREAM = HexColor("#F7F9FC")
MUTED = HexColor("#9FB0C7")
MUTED_2 = HexColor("#64748B")
GREEN = HexColor("#10B981")
RED = HexColor("#EF4444")
RED_SOFT = HexColor("#2A1622")

F_REG, F_MED, F_BOLD, F_XB = "Inter-Regular", "Inter-SemiBold", "Inter-Bold", "Inter-ExtraBold"
H_ = H  # alias used inside slide functions for clarity


def register_fonts() -> None:
    for name in ("Inter-Regular", "Inter-SemiBold", "Inter-Bold", "Inter-ExtraBold"):
        path = os.path.join(FONT_DIR, name + ".ttf")
        if not os.path.exists(path):
            raise SystemExit(f"missing font file: {path}")
        pdfmetrics.registerFont(TTFont(name, path))


# ─────────────────────────────────────────────────────────────
# Text primitives — every string is measured before it is drawn
# ─────────────────────────────────────────────────────────────
def tw(s: str, font: str, size: float, tracking: float = 0.0) -> float:
    """Width of a string including optional letter tracking."""
    w = pdfmetrics.stringWidth(s, font, size)
    if tracking and len(s) > 1:
        w += tracking * (len(s) - 1)
    return w




def txt(c, x, top, s, font=F_REG, size=12, color=WHITE, align="left", tracking=0.0):
    """Draw one line. `top` is the visual top of the glyphs, from the slide top."""
    if not s:
        return 0.0
    w = tw(s, font, size, tracking)
    if align == "center":
        x -= w / 2
    elif align == "right":
        x -= w
    y = (H - top) - size * 0.735          # approximate cap-height baseline
    c.setFont(font, size)
    c.setFillColor(color)
    # Always set Tc explicitly: it lives in the PDF graphics state, so a tracked
    # run would otherwise leak its letter-spacing into every later string.
    to = c.beginText(x, y)
    to.setFont(font, size)
    to.setCharSpace(tracking or 0)
    to.textOut(s)
    c.drawText(to)
    return w


def wrap(s: str, font: str, size: float, maxw: float, tracking: float = 0.0):
    lines, cur = [], ""
    for word in s.split():
        trial = (cur + " " + word).strip()
        if tw(trial, font, size, tracking) <= maxw:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def para(c, x, top, s, font=F_REG, size=10.5, color=MUTED, maxw=CW,
         leading=None, align="left", tracking=0.0):
    """Wrapped paragraph. Returns the `top` for the next element."""
    leading = leading or size * 1.42
    y = top
    for line in wrap(s, font, size, maxw, tracking):
        txt(c, x, y, line, font, size, color, align, tracking)
        y += leading
    return y


def fit(s: str, font: str, size: float, maxw: float, floor: float = 8.0) -> float:
    """Shrink `size` until the string fits inside `maxw`."""
    while size > floor and tw(s, font, size) > maxw:
        size -= 0.5
    return size


# ─────────────────────────────────────────────────────────────
# Shapes
# ─────────────────────────────────────────────────────────────
def bg(c, glow=True):
    """Vertical slate gradient + a soft gold bloom top-right."""
    for i in range(int(H)):
        t = i / (H - 1)
        col = Color(
            SLATE.red + (DARK.red - SLATE.red) * t,
            SLATE.green + (DARK.green - SLATE.green) * t,
            SLATE.blue + (DARK.blue - SLATE.blue) * t,
        )
        c.setFillColor(col)
        c.rect(0, H - i - 1, W, 1.2, stroke=0, fill=1)

    if glow:
        cx, cy = W - 90, H - 30
        for step in range(26, 0, -1):
            r = 30 + step * 16
            c.setFillColor(GOLD)
            c.setFillAlpha(0.016)
            c.circle(cx, cy, r, stroke=0, fill=1)
        c.setFillAlpha(1)


def card(c, x, top, w, h, fill=CARD, border=LINE, radius=10, lw=1.0):
    c.setFillColor(fill)
    c.setStrokeColor(border)
    c.setLineWidth(lw)
    c.roundRect(x, (H - top) - h, w, h, radius, stroke=1, fill=1)


def rule(c, x, top, w, h=3, color=GOLD, radius=None):
    c.setFillColor(color)
    if radius:
        c.roundRect(x, (H - top) - h, w, h, radius, stroke=0, fill=1)
    else:
        c.rect(x, (H - top) - h, w, h, stroke=0, fill=1)


def hline(c, x1, x2, top, color=LINE, lw=0.8, dash=None):
    c.setStrokeColor(color)
    c.setLineWidth(lw)
    if dash:
        c.setDash(*dash)
    c.line(x1, H - top, x2, H - top)
    c.setDash()


def arrow_down(c, x, top_from, top_to, color=GOLD, lw=1.6, head=5.5):
    """Vertical arrow: tip sits at `top_to` (further down the slide)."""
    c.setStrokeColor(color)
    c.setFillColor(color)
    c.setLineWidth(lw)
    c.line(x, H - top_from, x, H - top_to + head)
    p = c.beginPath()
    p.moveTo(x, H - top_to)                        # tip
    p.lineTo(x - head * 0.72, H - top_to + head)   # base is ABOVE the tip
    p.lineTo(x + head * 0.72, H - top_to + head)
    p.close()
    c.drawPath(p, stroke=0, fill=1)


def arrow_right(c, x_from, x_to, top, color=GOLD, lw=1.6, head=5.0):
    c.setStrokeColor(color)
    c.setFillColor(color)
    c.setLineWidth(lw)
    y = H - top
    c.line(x_from, y, x_to - head * 0.8, y)
    p = c.beginPath()
    p.moveTo(x_to, y)
    p.lineTo(x_to - head, y - head * 0.72)
    p.lineTo(x_to - head, y + head * 0.72)
    p.close()
    c.drawPath(p, stroke=0, fill=1)


# ── vector icons (all drawn inside a size x size box, top-left anchored) ──
def icon_star(c, cx, cy, r, color=GOLD):
    c.setFillColor(color)
    p = c.beginPath()
    pts = []
    for i in range(10):
        rad = r if i % 2 == 0 else r * 0.44
        a = -math.pi / 2 + i * math.pi / 5
        pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    p.moveTo(*pts[0])
    for pt in pts[1:]:
        p.lineTo(*pt)
    p.close()
    c.drawPath(p, stroke=0, fill=1)


def icon_check(c, cx, cy, s=13, color=GOLD, lw=2.0):
    c.setStrokeColor(color)
    c.setLineWidth(lw)
    c.setLineCap(1)
    c.setLineJoin(1)
    p = c.beginPath()
    p.moveTo(cx - s * 0.42, cy + s * 0.03)
    p.lineTo(cx - s * 0.12, cy - s * 0.29)
    p.lineTo(cx + s * 0.44, cy + s * 0.33)
    c.drawPath(p, stroke=1, fill=0)


def icon_cross(c, cx, cy, s=12, color=RED, lw=2.0):
    c.setStrokeColor(color)
    c.setLineWidth(lw)
    c.setLineCap(1)
    d = s * 0.38
    c.line(cx - d, cy + d, cx + d, cy - d)
    c.line(cx + d, cy + d, cx - d, cy - d)


def icon_shield(c, cx, cy, s=22, color=GOLD, lw=1.8):
    top_y, bot_y = cy + s * 0.50, cy - s * 0.50
    left, right = cx - s * 0.42, cx + s * 0.42
    c.setStrokeColor(color)
    c.setLineWidth(lw)
    c.setLineJoin(1)
    p = c.beginPath()
    p.moveTo(cx, top_y)
    p.lineTo(right, top_y - s * 0.22)
    p.lineTo(right, top_y - s * 0.52)
    p.curveTo(right, top_y - s * 0.82, cx + s * 0.16, top_y - s * 0.94, cx, bot_y)
    p.curveTo(cx - s * 0.16, top_y - s * 0.94, left, top_y - s * 0.82, left, top_y - s * 0.52)
    p.lineTo(left, top_y - s * 0.22)
    p.close()
    c.drawPath(p, stroke=1, fill=0)
    q = c.beginPath()
    q.moveTo(cx - s * 0.14, cy - s * 0.02)
    q.lineTo(cx - s * 0.02, cy - s * 0.16)
    q.lineTo(cx + s * 0.18, cy + s * 0.14)
    c.drawPath(q, stroke=1, fill=0)


def icon_portal(c, cx, cy, s=22, color=GOLD, lw=1.7):
    """A front-desk console."""
    w, h = s * 0.78, s * 0.54
    top_y = cy + s * 0.34
    c.setStrokeColor(color)
    c.setLineWidth(lw)
    c.setLineJoin(1)
    c.setLineCap(1)
    c.roundRect(cx - w / 2, top_y - h, w, h, 2.4, stroke=1, fill=0)
    c.line(cx, top_y - h, cx, top_y - h - s * 0.13)
    c.line(cx - s * 0.17, top_y - h - s * 0.13, cx + s * 0.17, top_y - h - s * 0.13)
    for i in range(2):
        yy = top_y - h + s * 0.15 + i * s * 0.13
        c.line(cx - w / 2 + 4.2, yy, cx - w / 2 + 4.2 + (w - 8.4) * (0.74 - i * 0.24), yy)


def icon_qr(c, cx, cy, s=22, color=GOLD, lw=1.6):
    span = s * 0.80
    q = span * 0.40
    gap = span - 2 * q
    x0 = cx - span / 2
    y1 = cy + span / 2
    c.setStrokeColor(color)
    c.setLineWidth(lw)
    for dx, dy in ((0, 0), (1, 0), (0, 1)):
        c.roundRect(x0 + dx * (q + gap), y1 - q - dy * (q + gap), q, q, 1.5, stroke=1, fill=0)
    c.setFillColor(color)
    for px, py in ((x0 + q + gap + 1.5, y1 - span + 1.5),
                   (x0 + span - 3.4, y1 - span + 1.5),
                   (x0 + span - 3.4, y1 - q - gap - 2.0)):
        c.rect(px, py, 2.6, 2.6, stroke=0, fill=1)


def icon_mail(c, cx, cy, s=22, color=GOLD, lw=1.7):
    w, h = s * 0.84, s * 0.58
    left, bottom = cx - w / 2, cy - h / 2
    c.setStrokeColor(color)
    c.setLineWidth(lw)
    c.setLineJoin(1)
    c.roundRect(left, bottom, w, h, 2.2, stroke=1, fill=0)
    p = c.beginPath()
    p.moveTo(left + 1.2, bottom + h - 1.2)
    p.lineTo(cx, bottom + h * 0.40)
    p.lineTo(left + w - 1.2, bottom + h - 1.2)
    c.drawPath(p, stroke=1, fill=0)


def icon_chat(c, cx, cy, s=22, color=GOLD, lw=1.7):
    """Speech bubble with an inner dot — WhatsApp-style."""
    c.setStrokeColor(color)
    c.setLineWidth(lw)
    c.setLineJoin(1)
    p = c.beginPath()
    p.moveTo(cx - s * 0.34, cy + s * 0.34)
    p.curveTo(cx - s * 0.50, cy + s * 0.10, cx - s * 0.30, cy - s * 0.34, cx, cy - s * 0.34)
    p.curveTo(cx + s * 0.34, cy - s * 0.34, cx + s * 0.50, cy + s * 0.06, cx + s * 0.26, cy + s * 0.34)
    p.curveTo(cx + s * 0.10, cy + s * 0.46, cx - s * 0.16, cy + s * 0.44, cx - s * 0.34, cy + s * 0.34)
    p.close()
    c.drawPath(p, stroke=1, fill=0)
    c.setFillColor(color)
    c.circle(cx, cy + s * 0.02, 1.7, stroke=0, fill=1)


def icon_clock(c, cx, cy, s=22, color=GOLD, lw=1.7):
    c.setStrokeColor(color)
    c.setLineWidth(lw)
    c.setLineCap(1)
    c.circle(cx, cy, s * 0.44, stroke=1, fill=0)
    c.line(cx, cy, cx, cy + s * 0.24)
    c.line(cx, cy, cx + s * 0.18, cy)


def icon_chart(c, cx, cy, s=22, color=GOLD, lw=1.7):
    c.setStrokeColor(color)
    c.setLineWidth(lw)
    c.setLineCap(1)
    base = cy - s * 0.34
    for i, ht in enumerate((0.36, 0.54, 0.72)):
        x = cx - s * 0.30 + i * s * 0.30
        c.line(x, base, x, base + s * ht * 0.78)
    c.line(cx - s * 0.42, base, cx + s * 0.42, base)


def icon_pin(c, cx, cy, s=22, color=GOLD, lw=1.7):
    top_y = cy + s * 0.48
    c.setStrokeColor(color)
    c.setLineWidth(lw)
    c.setLineJoin(1)
    p = c.beginPath()
    p.moveTo(cx, cy - s * 0.50)
    p.curveTo(cx - s * 0.44, cy + s * 0.02, cx - s * 0.40, top_y, cx, top_y)
    p.curveTo(cx + s * 0.40, top_y, cx + s * 0.44, cy + s * 0.02, cx, cy - s * 0.50)
    p.close()
    c.drawPath(p, stroke=1, fill=0)
    c.circle(cx, cy + s * 0.14, s * 0.15, stroke=1, fill=0)


def icon_money(c, cx, cy, s=22, color=GOLD, lw=1.7):
    c.setStrokeColor(color)
    c.setLineWidth(lw)
    c.circle(cx, cy, s * 0.44, stroke=1, fill=0)
    c.setFont(F_BOLD, s * 0.42)
    c.setFillColor(color)
    c.drawCentredString(cx, cy - s * 0.15, "\u20b9")


def icon_badge(c, x, top, size=44, icon=icon_shield, colour=GOLD, icon_s=22, radius=12):
    """Rounded icon plate. `top` is the plate's top edge; icon is centred inside."""
    c.setFillColor(CARD_2)
    c.setStrokeColor(colour)
    c.setLineWidth(0.9)
    c.roundRect(x, (H - top) - size, size, size, radius, stroke=1, fill=1)
    icon(c, x + size / 2, (H - top) - size / 2, icon_s, colour)


# ═════════════════════════════════════════════════════════════
# Shared slide furniture
# ═════════════════════════════════════════════════════════════
def footer(c, page_no):
    hline(c, M, W - M, 498, LINE, 0.7)
    txt(c, M, 510, "SMART PURSUIT AUTOMATION", F_MED, 8, MUTED_2, tracking=1.1)
    txt(c, W - M, 510, f"{page_no:02d} / 08", F_MED, 8, MUTED_2, align="right", tracking=1.1)


def content_header(c, kicker, title, lede=None):
    """Gold rail + kicker + title (+ optional lede). Returns the next free top."""
    rule(c, M, 62, 3, 12, GOLD)
    txt(c, M + 12, 62, kicker, F_BOLD, 8.5, GOLD, tracking=1.7)

    size = fit(title, F_XB, 28, CW)
    txt(c, M, 86, title, F_XB, size, WHITE)

    nxt = 86 + size * 1.05 + 12
    if lede:
        nxt = para(c, M, nxt + 2, lede, F_REG, 11.5, MUTED, maxw=CW - 60, leading=15.5)
    return nxt + 14


# ═════════════════════════════════════════════════════════════
# Slide 1 — Title
# ═════════════════════════════════════════════════════════════
def slide_title(c):
    bg(c)

    # gold bloom behind the headline + faint outline ring for depth
    c.setStrokeColor(GOLD)
    c.setStrokeAlpha(0.10)
    c.setLineWidth(1)
    c.circle(W - 150, H - 150, 210, stroke=1, fill=0)
    c.setStrokeAlpha(1)

    # five stars
    for i in range(5):
        icon_star(c, M + 7 + i * 20, H - 74, 6.4, GOLD)

    txt(c, M, 96, "SMART PURSUIT AUTOMATION", F_BOLD, 9, GOLD, tracking=2.2)

    headline = ["Turn Every Happy Customer", "Into a 5-Star Google Review", "— Automatically"]
    y = 128
    for i, line in enumerate(headline):
        size = fit(line, F_XB, 42, CW)
        colour = GOLD if i == 1 else WHITE
        txt(c, M, y, line, F_XB, size, colour)
        y += 50

    rule(c, M, y + 12, 64, 3, GOLD, radius=1.5)

    txt(c, M, y + 34,
        "The 3-Channel Google Maps Growth & Reputation Shield for Local Businesses",
        F_MED, 15.5, CREAM)

    txt(c, M, y + 58,
        "Built for local and service businesses of every kind — any industry, any team size.",
        F_REG, 10.5, MUTED)

    # presenter pill
    label = "Smart Pursuit Automation · Live Demo Ready"
    lw = tw(label, F_MED, 10) + 34
    pill_top = 434
    c.setFillColor(CARD)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1)
    c.roundRect(M, (H - pill_top) - 30, lw, 30, 15, stroke=1, fill=1)
    c.setFillColor(GOLD)
    c.circle(M + 15, H - pill_top - 15, 3, stroke=0, fill=1)
    txt(c, M + 26, pill_top + 7.5, label, F_MED, 10, CREAM)

    footer(c, 1)


# ═════════════════════════════════════════════════════════════
# Slide 2 — The hidden revenue leak
# ═════════════════════════════════════════════════════════════
PROBLEMS = [
    ("01", "70%+", "of local buyers pick the top 3 Google Maps results",
     "They choose the listings with the most 5-star reviews. Fewer stars means fewer taps — no matter how good the service really is."),
    ("02", "90%", "of happy customers leave without reviewing",
     "Not because they are unhappy. Because nobody asks at the right moment — and the goodwill quietly evaporates."),
    ("03", "1", "angry customer can undo months of good work",
     "A single public 1-star review scares away dozens of future buyers who only glance at the star rating."),
]


def slide_problem(c):
    bg(c)
    y = content_header(
        c, "02 · THE HIDDEN REVENUE LEAK",
        "The Hidden Revenue Leak",
        "Three quiet problems costing local businesses customers every single week.",
    )

    top = max(y + 8, 192)
    h = 200
    gap = 20
    cw = (CW - gap * 2) / 3

    for i, (num, stat, head, body) in enumerate(PROBLEMS):
        x = M + i * (cw + gap)
        card(c, x, top, cw, h)
        rule(c, x + 1, top + 1, cw - 2, 3, GOLD if i == 0 else LINE, radius=1)

        txt(c, x + 18, top + 20, num, F_BOLD, 9, GOLD, tracking=1.4)
        txt(c, x + 18, top + 36, stat, F_XB, 32, WHITE)

        hy = para(c, x + 18, top + 82, head, F_MED, 11.5, CREAM,
                  maxw=cw - 36, leading=15.5)
        rule(c, x + 18, hy + 7, 22, 2, GOLD, radius=1)
        para(c, x + 18, hy + 17, body, F_REG, 9.6, MUTED,
             maxw=cw - 36, leading=13.6)

    # consequence bar
    by = top + h + 22
    card(c, M, by, CW, 52, CARD, GOLD, 10, 1.0)
    icon_star(c, M + 27, H_ - by - 26, 7.0, GOLD)
    txt(c, M + 46, by + 11,
        "Net effect: you deliver great service — and Google never hears about it.",
        F_MED, 10.6, CREAM)
    txt(c, M + 46, by + 29,
        "Every happy customer who walks out without reviewing is a future customer choosing a competitor.",
        F_REG, 9.2, MUTED)

    footer(c, 2)



# ═════════════════════════════════════════════════════════════
# Slide 3 — Funnel
# ═════════════════════════════════════════════════════════════
def slide_funnel(c):
    bg(c)
    content_header(
        c, "03 · HOW IT WORKS",
        "How Our Smart Rating Funnel Works",
        "One 15-second tap decides where every customer lands — public Google glory, or a private conversation with you.",
    )

    # ── entry node ──
    node_w, node_h, node_top = 356, 52, 186
    node_x = (W - node_w) / 2
    card(c, node_x, node_top, node_w, node_h, CARD_2, GOLD, 26, 1.2)
    txt(c, W / 2, node_top + 11, "Customer rates 1–5 stars in 15 seconds",
        F_MED, 12, WHITE, align="center")
    txt(c, W / 2, node_top + 29, "No app · no login · one tap",
        F_REG, 8.6, MUTED, align="center")

    # ── split connectors ──
    pw, gap, ptop, ph = 408, 16, 296, 152
    px = [M, M + pw + gap]
    cx_l, cx_r = px[0] + pw / 2, px[1] + pw / 2

    arrow_down(c, W / 2, node_top + node_h + 2, 268, GOLD, 1.7, 5.0)
    hline(c, cx_l, cx_r, 270, LINE, 1.1)
    arrow_down(c, cx_l, 270, ptop - 3, GOLD, 1.7, 5.0)
    arrow_down(c, cx_r, 270, ptop - 3, GOLD, 1.7, 5.0)

    # ── two paths ──
    paths = [
        (GOLD, "PATH A", "4–5 STARS", "Straight to Google Maps",
         ["Redirects to their Google Maps review box",
          "Fresh 5-star signals lift local ranking",
          "One tap — the review box opens pre-loaded"],
         "Result: a new public 5-star review"),
        (RED, "PATH B", "1–3 STARS", "Private shield, owner alerted",
         ["Opens a private apology form and logs the issue",
          "Instant owner email alert fires immediately",
          "Recovered BEFORE it ever reaches Google"],
         "Result: the issue is fixed, Google never sees it"),
    ]

    for i, (accent, tag, stars, title, bullets, result) in enumerate(paths):
        x = px[i]
        card(c, x, ptop, pw, ph)
        rule(c, x + 1, ptop + 1, pw - 2, 3, accent, radius=1)

        c.setFillColor(accent)
        c.roundRect(x + 18, (H_ - ptop) - 33, 78, 15, 7.5, stroke=0, fill=1)
        txt(c, x + 57, ptop + 19, tag, F_BOLD, 7.6, SLATE, align="center", tracking=1.2)
        txt(c, x + 104, ptop + 18, stars, F_BOLD, 9.4, accent, tracking=1.0)

        txt(c, x + 18, ptop + 42, title, F_XB, 15, WHITE)

        by = ptop + 66
        for b in bullets:
            c.setFillColor(accent)
            c.circle(x + 21, H_ - by - 4.4, 1.8, stroke=0, fill=1)
            by = para(c, x + 32, by, b, F_REG, 9.6, MUTED, maxw=pw - 54, leading=13.2) + 2.5

        hline(c, x + 18, x + pw - 18, ptop + ph - 32, LINE, 0.7)
        txt(c, x + 18, ptop + ph - 23, result, F_MED, 8.4, accent)

    footer(c, 3)



# ═════════════════════════════════════════════════════════════
# Slide 4 — Three channels
# ═════════════════════════════════════════════════════════════
def slide_channels(c):
    bg(c)
    y = content_header(
        c, "04 · THREE CHANNELS, ONE SYSTEM",
        "3 Channels Working Together — Zero Missed Customers",
        "However a customer walks in, the ask still reaches them — at the counter, on WhatsApp, and in their inbox.",
    )

    top = max(y + 6, 190)
    h = 224
    gap = 20
    cw = (CW - gap * 2) / 3

    chans = [
        (icon_portal, "Receptionist Front-Desk Portal",
         ["PIN-protected web console",
          "1-click pre-filled WhatsApp check-in",
          "Live dashboard: reviews, ratings, complaints",
          "Your receptionist needs zero training"]),
        (icon_qr, "Printable Counter QR Standee",
         ["Instant walk-in scans",
          "No app, no download, no login",
          "Print A5 once, use it every day",
          "Works for walk-ins and waiting-room guests"]),
        (icon_mail, "3-Touch Automated Email Follow-Up",
         ["+2 hours, Day 2, Day 5 smart reminders",
          "Auto-stops the moment they rate",
          "Never nags a customer twice",
          "Runs quietly in the background"]),
    ]

    for i, (ic, title, bullets) in enumerate(chans):
        x = M + i * (cw + gap)
        card(c, x, top, cw, h)
        icon_badge(c, x + 18, top + 18, 44, ic, GOLD, 23)

        # bottom-align titles so the gold rule keeps one constant gap
        n_lines = len(wrap(title, F_XB, 13, cw - 36))
        title_top = top + 97 - (n_lines - 1) * 17
        para(c, x + 18, title_top, title, F_XB, 13, WHITE, maxw=cw - 36, leading=17)
        rule(c, x + 18, top + 122, 26, 2, GOLD, radius=1)

        by = top + 136
        for b in bullets:
            c.setFillColor(GOLD)
            c.circle(x + 21, H_ - by - 4.4, 1.8, stroke=0, fill=1)
            by = para(c, x + 32, by, b, F_REG, 9.6, MUTED, maxw=cw - 54, leading=14.2) + 8.2

    footer(c, 4)



# ═════════════════════════════════════════════════════════════
# Slide 5 — Before vs after
# ═════════════════════════════════════════════════════════════
COMPARE = [
    ("Asking every customer manually — and forgetting", "100% automated follow-up, three touches, zero effort"),
    ("Public 1-star surprises with no warning", "Private complaint shield catches it before Google"),
    ("₹3,500+/mo SaaS fees just to ask for reviews", "₹0/mo recurring software cost on Starter"),
]


def slide_compare(c):
    bg(c)
    y = content_header(
        c, "05 · BEFORE vs AFTER",
        "Why Business Owners Love It",
        "Same customers. Same service quality. Completely different reputation trajectory.",
    )

    top = max(y + 8, 192)
    half = CW / 2
    hdr_h, row_h = 54, 54
    body_top = top + hdr_h
    body_h = row_h * 3

    # ── header band ──
    c.setFillColor(RED_SOFT)
    c.rect(M, (H_ - top) - hdr_h, half, hdr_h, stroke=0, fill=1)
    c.setFillColor(CARD_2)
    c.rect(M + half, (H_ - top) - hdr_h, half, hdr_h, stroke=0, fill=1)

    for hx, accent, kicker, title in (
        (M, RED, "WITHOUT OUR SYSTEM", "Without Our System"),
        (M + half, GOLD, "WITH SMART PURSUIT", "With Smart Pursuit"),
    ):
        c.setFillColor(accent)
        c.rect(hx, (H_ - top) - 3, half, 3, stroke=0, fill=1)
        txt(c, hx + 22, top + 13, kicker, F_BOLD, 8.2, accent, tracking=1.5)
        txt(c, hx + 22, top + 28, title, F_XB, 14.5, WHITE)

    # ── body ──
    c.setFillColor(CARD)
    c.rect(M + half, (H_ - body_top) - body_h, half, body_h, stroke=0, fill=1)
    c.setFillColor(HexColor("#1A1420"))
    c.rect(M, (H_ - body_top) - body_h, half, body_h, stroke=0, fill=1)

    for r, (without, with_) in enumerate(COMPARE):
        ry = body_top + r * row_h
        if r:
            hline(c, M, W - M, ry, LINE, 0.7)
        for col, (accent, text, is_pos) in enumerate(((RED, without, False), (GOLD, with_, True))):
            cx = M + col * half
            if is_pos:
                icon_check(c, cx + 26, H_ - ry - row_h / 2, 9.0, accent, 2.0)
            else:
                icon_cross(c, cx + 26, H_ - ry - row_h / 2, 8.0, accent, 1.9)
            para(c, cx + 42, ry + 15, text, F_REG, 9.8,
                 CREAM if is_pos else MUTED, maxw=half - 64, leading=13.4)

    # ── outer frame + centre divider ──
    c.setStrokeColor(LINE)
    c.setLineWidth(1)
    c.rect(M, (H_ - top) - (hdr_h + body_h), CW, hdr_h + body_h, stroke=1, fill=0)
    c.line(M + half, H_ - top, M + half, H_ - body_top - body_h)

    # ── summary ──
    sy = body_top + body_h + 20
    card(c, M, sy, CW, 50, CARD, LINE, 10, 1.0)
    icon_shield(c, M + 28, H_ - sy - 25, 20, GOLD, 1.6)
    txt(c, M + 48, sy + 10,
        "Net effect: same customers, same service — the reputation compounds instead of leaking.",
        F_MED, 10.4, CREAM)
    txt(c, M + 48, sy + 28,
        "One is a hope that people review you. The other is a system that makes it happen.",
        F_REG, 9.0, MUTED)

    footer(c, 5)



# ═════════════════════════════════════════════════════════════
# Slide 6 — ROI
# ═════════════════════════════════════════════════════════════
ROI = [
    ("15–25", "new 5-star reviews", "from customers you already served"),
    ("Top 3", "Google Maps pack", "where buyers actually tap"),
    ("5–15", "extra walk-ins / bookings", "every month, on autopilot"),
    ("₹25,000–₹1,00,000+", "extra revenue", "from a single setup"),
]


def slide_roi(c):
    bg(c)
    y = content_header(
        c, "06 · REAL ROI MATH",
        "Real ROI Math — Pays for Itself With 1–2 Customers",
        "A small move up the Maps pack turns into an outsized move in the bank account.",
    )

    top = max(y + 34, 246)
    h = 104
    gap = 24
    widths = [180, 168, 192, 220]          # last chip gets room for the full ₹ range
    xs = [M]
    for gw in widths[:-1]:
        xs.append(xs[-1] + gw + gap)

    for i, (big, label, note) in enumerate(ROI):
        x, cw = xs[i], widths[i]
        last = i == 3
        card(c, x, top, cw, h, CARD_2 if last else CARD, GOLD if last else LINE,
             10, 1.2 if last else 1.0)

        size = fit(big, F_XB, 20, cw - 24)
        txt(c, x + 12, top + 16, big, F_XB, size, GOLD if last else WHITE)
        ty = para(c, x + 12, top + 46, label, F_MED, 9.6, CREAM, maxw=cw - 24, leading=12.6)
        para(c, x + 12, ty + 2, note, F_REG, 8.4, MUTED, maxw=cw - 24, leading=11.4)

        if not last:
            arrow_right(c, x + cw + 5, x + cw + gap - 5, top + h / 2, GOLD, 1.5, 4.6)

    cy = top + h + 26
    card(c, M, cy, CW, 54, CARD, GOLD, 10, 1.0)
    icon_star(c, M + 26, H_ - cy - 27, 7.5, GOLD)
    txt(c, M + 44, cy + 13,
        "One satisfied customer referred to Google is usually enough to cover the entire setup.",
        F_MED, 11, CREAM)
    txt(c, M + 44, cy + 31,
        "Everything after that is margin. No ad spend, no monthly software tax.",
        F_REG, 9.4, MUTED)

    txt(c, M, cy + 66,
        "Illustrative ranges for a typical local business with an active Google Business Profile.",
        F_REG, 7.8, MUTED_2)

    footer(c, 6)



# ═════════════════════════════════════════════════════════════
# Slide 7 — Pricing
# ═════════════════════════════════════════════════════════════
STARTER_FEATURES = [
    "Custom white-label Front-Desk Portal",
    "1-click WhatsApp check-in",
    "Counter QR standee",
    "3-touch automated email follow-up",
    "Private complaint shield",
    "24-hour setup · zero monthly software fees",
]
PRO_FEATURES = [
    "Everything in Starter, plus:",
    "Automated WhatsApp / SMS API integration",
    "Monthly Google Maps ranking & reputation report",
    "Priority support",
]


def slide_pricing(c):
    bg(c)
    y = content_header(
        c, "07 · PACKAGES",
        "Simple, Transparent Packages",
        "One-time setup. No lock-in. The Google profile and all customer data stay yours.",
    )

    top = max(y + 4, 186)
    h = 272
    gap = 20
    cw = (CW - gap) / 2

    # ── Starter ──
    x = M
    card(c, x, top, cw, h, CARD, LINE, 12)
    txt(c, x + 20, top + 18, "STARTER GROWTH ENGINE", F_BOLD, 8.6, GOLD, tracking=1.5)
    txt(c, x + 20, top + 34, "₹14,999", F_XB, 30, WHITE)
    txt(c, x + 20 + tw("₹14,999", F_XB, 30) + 8, top + 48, "/ $299", F_MED, 13, MUTED)
    txt(c, x + 20, top + 74, "One-time setup", F_MED, 9.4, CREAM, tracking=0.6)

    sx = x + cw - 20
    sw = tw("₹24,999", F_MED, 10.5)
    txt(c, sx, top + 36, "₹24,999", F_MED, 10.5, MUTED_2, align="right")
    c.setStrokeColor(MUTED_2)
    c.setLineWidth(1)
    c.line(sx - sw, H_ - top - 40, sx, H_ - top - 40)
    txt(c, sx, top + 52, "Regular price", F_REG, 7.6, MUTED_2, align="right")

    hline(c, x + 20, x + cw - 20, top + 96, LINE, 0.7)
    fy = top + 108
    for f in STARTER_FEATURES:
        icon_check(c, x + 25, H_ - fy - 4, 8.4, GOLD, 1.9)
        fy = para(c, x + 37, fy, f, F_REG, 9.5, MUTED, maxw=cw - 59, leading=12.6) + 5.8

    hline(c, x + 20, x + cw - 20, top + h - 38, LINE, 0.7)
    txt(c, x + 20, top + h - 29, "Best for owners who want one payment and no recurring cost.",
        F_MED, 8.4, GOLD)

    # ── Pro ──
    x = M + cw + gap
    card(c, x, top, cw, h, CARD_2, GOLD, 12, 1.6)
    c.setFillColor(GOLD)
    c.roundRect(x + cw - 106, (H_ - top) - 30, 90, 17, 8.5, stroke=0, fill=1)
    txt(c, x + cw - 61, top + 18.5, "HANDS-FREE", F_BOLD, 7.2, SLATE, align="center", tracking=1.0)

    txt(c, x + 20, top + 18, "PRO HANDS-FREE EDITION", F_BOLD, 8.6, GOLD, tracking=1.5)
    txt(c, x + 20, top + 34, "₹19,999", F_XB, 30, WHITE)
    txt(c, x + 20 + tw("₹19,999", F_XB, 30) + 8, top + 48, "/ $399 setup", F_MED, 13, MUTED)
    txt(c, x + 20, top + 74, "plus ₹2,499/mo  ·  $49/mo care plan", F_MED, 9.4, CREAM, tracking=0.4)

    hline(c, x + 20, x + cw - 20, top + 96, LINE, 0.7)
    fy = top + 108
    for i, f in enumerate(PRO_FEATURES):
        icon_check(c, x + 25, H_ - fy - 4, 8.4, GOLD, 1.9)
        fy = para(c, x + 37, fy, f, F_MED if i == 0 else F_REG, 9.5,
                  CREAM if i == 0 else MUTED, maxw=cw - 59, leading=12.6) + 6.0

    # what the care plan actually covers
    bx = top + 182
    c.setFillColor(SLATE)
    c.setStrokeColor(LINE)
    c.setLineWidth(0.8)
    c.roundRect(x + 20, (H_ - bx) - 46, cw - 40, 46, 8, stroke=1, fill=1)
    txt(c, x + 32, bx + 9, "WHAT THE ₹2,499/mo COVERS", F_BOLD, 7.2, GOLD, tracking=1.2)
    para(c, x + 32, bx + 21,
         "WhatsApp & SMS API usage, your monthly Maps ranking report, and priority support.",
         F_REG, 8.5, MUTED, maxw=cw - 64, leading=11.4)

    hline(c, x + 20, x + cw - 20, top + h - 38, LINE, 0.7)
    txt(c, x + 20, top + h - 29, "Best for owners who never want to touch the system.",
        F_MED, 8.4, GOLD)

    footer(c, 7)



# ═════════════════════════════════════════════════════════════
# Slide 8 — CTA
# ═════════════════════════════════════════════════════════════
def slide_cta(c):
    bg(c)
    rule(c, M, 62, 3, 12, GOLD)
    txt(c, M + 12, 62, "08 · ZERO-RISK FREE PILOT", F_BOLD, 8.5, GOLD, tracking=1.7)

    h1 = "Experience It Live at Your Front Desk"
    txt(c, M, 86, h1, F_XB, fit(h1, F_XB, 30, CW), WHITE)
    txt(c, M, 122, "— 7-Day Free Pilot", F_XB, 30, GOLD)

    sub = ("We brand the portal, QR standee, and 3-touch review engine for your business "
           "in 24 hours. Test it with real customers for 7 days—only pay ₹14,999 ($299) "
           "once your team sees how effortlessly it runs.")
    sub_end = para(c, M, 158, sub, F_REG, 10.6, MUTED, maxw=CW - 30, leading=15.6)

    top = max(sub_end + 14, 208)
    h = 124
    gap = 20
    cw = (CW - gap * 2) / 3
    steps = [
        ("DAY 1", "15-min custom setup",
         "We brand the portal, QR standee and review engine around your business."),
        ("DAYS 2–7", "Test live with your customers",
         "Send the 3-channel ask to real customers and watch the reviews land."),
        ("DAY 7", "Keep it forever for a one-time ₹14,999 ($299)",
         "No recurring software fee — the engine and all your data stay yours."),
    ]

    # connectors first, so the cards cover the parts that run underneath
    for i in range(2):
        x = M + i * (cw + gap)
        hline(c, x + cw + 5, x + cw + gap - 5, top + 19, LINE, 1.0, dash=(2, 2))

    for i, (kicker, title, body) in enumerate(steps):
        x = M + i * (cw + gap)
        card(c, x, top, cw, h, CARD_2 if i == 2 else CARD,
             GOLD if i == 2 else LINE, 10, 1.2 if i == 2 else 1.0)

        c.setFillColor(GOLD)
        c.circle(x + 26, H_ - top - 19, 4.4, stroke=0, fill=1)
        c.setFillColor(CARD_2 if i == 2 else CARD)
        c.circle(x + 26, H_ - top - 19, 2.1, stroke=0, fill=1)

        txt(c, x + 38, top + 14, kicker, F_BOLD, 8.2, GOLD, tracking=1.4)
        ty = para(c, x + 20, top + 36, title, F_XB, 12.5, WHITE, maxw=cw - 40, leading=16)
        para(c, x + 20, max(ty + 6, top + 74), body, F_REG, 9.3, MUTED,
             maxw=cw - 40, leading=13.4)

    cy = top + h + 28
    card(c, M, cy, CW, 66, CARD, GOLD, 12, 1.0)
    icon_badge(c, M + 16, cy + 14, 38, icon_chat, GOLD, 19, 10)

    txt(c, M + 68, cy + 15, "Vamsi · Smart Pursuit Automation · Live Demo & Custom Setup",
        F_MED, 12, WHITE)
    txt(c, M + 68, cy + 35,
        "Custom setup for any customer-facing business — live in 24 hours.",
        F_REG, 9.2, MUTED)

    footer(c, 8)

# ═════════════════════════════════════════════════════════════
# PDF assembly
# ═════════════════════════════════════════════════════════════
def build_pdf(path=PDF_PATH):
    register_fonts()
    c = pdfcanvas.Canvas(path, pagesize=(W, H))
    c.setTitle("Turn Every Happy Customer Into a 5-Star Google Review — Automatically")
    c.setAuthor("Smart Pursuit Automation")
    c.setSubject("Google Review Engine — 3-Channel Google Maps Growth & Reputation Shield")
    c.setCreator("sales/build_deck.py")

    for fn in (slide_title, slide_problem, slide_funnel, slide_channels,
               slide_compare, slide_roi, slide_pricing, slide_cta):
        fn(c)
        c.showPage()

    c.save()
    return path


# ═════════════════════════════════════════════════════════════
# PPTX assembly (editable source)
# ═════════════════════════════════════════════════════════════
def build_pptx(path=PPTX_PATH):
    """Mirror of the PDF, authored on the same 960x540 grid so both stay in sync."""
    from pptx import Presentation
    from pptx.util import Emu, Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
    from pptx.enum.text import PP_ALIGN, MSO_ANCHOR, MSO_AUTO_SIZE

    prs = Presentation()
    prs.slide_width = Emu(960 * 12700)      # 13.333 in
    prs.slide_height = Emu(540 * 12700)     # 7.5 in
    BLANK = prs.slide_layouts[6]

    def E(v):
        return Emu(int(round(v * 12700)))

    def C(hx):
        return RGBColor.from_string(hx)

    SLATE_H, DARK_H = "0F172A", "070C16"
    CARD_H, CARD2_H, LINE_H = "141F36", "18243E", "26324B"
    GOLD_H, GOLD_LT_H, WHITE_H = "F59E0B", "FBBF24", "FFFFFF"
    MUTED_H, MUTED2_H, CREAM_H = "9FB0C7", "64748B", "F7F9FC"
    RED_H, REDSOFT_H = "EF4444", "1A1420"
    FACE = "Arial"          # Arial is on every machine; the PDF carries Inter

    def slide():
        s = prs.slides.add_slide(BLANK)
        bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, E(960), E(540))
        try:
            bg.fill.gradient()
            bg.fill.gradient_stops[0].color.rgb = C(SLATE_H)
            bg.fill.gradient_stops[1].color.rgb = C(DARK_H)
            bg.fill.gradient_angle = 90
        except Exception:
            bg.fill.solid()
            bg.fill.fore_color.rgb = C(SLATE_H)
        bg.line.fill.background()
        bg.shadow.inherit = False
        return s

    def rect(s, x, top, w, h, fill=None, line=None, lw=1.0, radius=0):
        kind = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
        shp = s.shapes.add_shape(kind, E(x), E(top), E(max(w, 0.6)), E(max(h, 0.6)))
        if radius:
            try:
                shp.adjustments[0] = min(0.5, radius / max(1.0, min(w, h)))
            except Exception:
                pass
        if fill:
            shp.fill.solid()
            shp.fill.fore_color.rgb = C(fill)
        else:
            shp.fill.background()
        if line:
            shp.line.color.rgb = C(line)
            shp.line.width = Pt(lw)
        else:
            shp.line.fill.background()
        shp.shadow.inherit = False
        return shp

    def pill(s, x, top, w, h, fill, line=None, lw=1.0):
        return rect(s, x, top, w, h, fill, line, lw, radius=h / 2)

    def line(s, x1, top1, x2, top2, colour=LINE_H, lw=1.0):
        cn = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, E(x1), E(top1), E(x2), E(top2))
        cn.line.color.rgb = C(colour)
        cn.line.width = Pt(lw)
        return cn

    def text(s, x, top, w, h, content, size=12, colour=WHITE_H, bold=False,
             align=PP_ALIGN.LEFT, leading=1.18, anchor=MSO_ANCHOR.TOP):
        tb = s.shapes.add_textbox(E(x), E(top - size * 0.11), E(w), E(h))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.auto_size = MSO_AUTO_SIZE.NONE
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.vertical_anchor = anchor
        p = tf.paragraphs[0]
        p.alignment = align
        p.line_spacing = leading
        p.space_before = Pt(0)
        p.space_after = Pt(0)
        runs = [(content, colour, bold, size)] if isinstance(content, str) else content
        for label, col, bo, sz in runs:
            r = p.add_run()
            r.text = label
            r.font.size = Pt(sz if sz else size)
            r.font.bold = bo if bo is not None else bold
            r.font.name = FACE
            r.font.color.rgb = C(col if col else colour)
        return tb

    # ── vector icons drawn from primitives ──
    def icon_check(s, x, top, size, colour=GOLD_H, lw=1.9):
        line(s, x, top + size * 0.55, x + size * 0.36, top + size * 0.92, colour, lw)
        line(s, x + size * 0.36, top + size * 0.92, x + size, top + size * 0.10, colour, lw)

    def icon_cross(s, x, top, size, colour=RED_H, lw=1.9):
        line(s, x, top, x + size, top + size, colour, lw)
        line(s, x + size, top, x, top + size, colour, lw)

    def icon_star(s, cx, cy, dia, colour=GOLD_H):
        st = s.shapes.add_shape(MSO_SHAPE.STAR_5_POINT, E(cx - dia / 2), E(cy - dia / 2), E(dia), E(dia))
        st.fill.solid()
        st.fill.fore_color.rgb = C(colour)
        st.line.fill.background()
        st.shadow.inherit = False
        return st

    def badge(s, x, top, size=44, kind="portal", colour=GOLD_H):
        rect(s, x, top, size, size, CARD2_H, colour, 0.9, radius=12)
        cx, cy = x + size / 2, top + size / 2
        if kind == "portal":
            rect(s, cx - 8.5, cy - 7, 17, 11.5, None, colour, 1.4, radius=2)
            rect(s, cx - 3, cy + 5.5, 6, 1.6, colour)
            rect(s, cx - 0.6, cy + 4.5, 1.2, 3.0, colour)
        elif kind == "qr":
            for dx, dy in ((0, 0), (1, 0), (0, 1)):
                rect(s, cx - 8 + dx * 10, cy - 8 + dy * 10, 6.4, 6.4, None, colour, 1.3, radius=1.2)
            for dx, dy in ((11, 11), (7.4, 4.2), (11, 4.2)):
                rect(s, cx - 8 + dx, cy - 8 + dy, 2.4, 2.4, colour)
        elif kind == "mail":
            rect(s, cx - 9, cy - 6.5, 18, 13, None, colour, 1.4, radius=1.6)
            line(s, cx - 8.6, cy - 5.8, cx, cy + 0.6, colour, 1.4)
            line(s, cx, cy + 0.6, cx + 8.6, cy - 5.8, colour, 1.4)
        elif kind == "chat":
            rect(s, cx - 9, cy - 7.5, 18, 13.5, None, colour, 1.4, radius=5)
            rect(s, cx - 1.7, cy - 1.7, 3.4, 3.4, colour, radius=1.7)
        elif kind == "pin":
            pin = s.shapes.add_shape(MSO_SHAPE.OVAL, E(cx - 7), E(cy - 7), E(14), E(14))
            pin.fill.background()
            pin.line.color.rgb = C(colour)
            pin.line.width = Pt(1.5)
            pin.shadow.inherit = False
            dot = s.shapes.add_shape(MSO_SHAPE.OVAL, E(cx - 2.2), E(cy - 2.2), E(4.4), E(4.4))
            dot.fill.solid()
            dot.fill.fore_color.rgb = C(colour)
            dot.line.fill.background()
            dot.shadow.inherit = False

    def footer(s, page_no):
        rect(s, 64, 497.4, 832, 0.8, fill=LINE_H)
        text(s, 64, 505, 400, 12, "SMART PURSUIT AUTOMATION", size=8, colour=MUTED2_H, bold=True)
        text(s, 596, 505, 300, 12, "%02d / 08" % page_no, size=8, colour=MUTED2_H,
             bold=True, align=PP_ALIGN.RIGHT)

    def header(s, kicker, title, lede=None):
        rect(s, 64, 62, 3, 12, fill=GOLD_H)
        text(s, 76, 61, 560, 12, kicker, size=8.5, colour=GOLD_H, bold=True)
        text(s, 64, 86, 832, 34, title, size=28, colour=WHITE_H, bold=True, leading=1.02)
        if lede:
            text(s, 64, 128, 770, 30, lede, size=11.5, colour=MUTED_H, leading=1.28)

    # ══ 1 · Title ══
    s = slide()
    for i in range(5):
        icon_star(s, 64 + 7 + i * 20, 74, 13)
    text(s, 64, 92, 700, 14, "SMART PURSUIT AUTOMATION", size=9, colour=GOLD_H, bold=True)
    text(s, 64, 128, 860, 44, "Turn Every Happy Customer", size=40, colour=WHITE_H, bold=True, leading=1.05)
    text(s, 64, 178, 860, 44, "Into a 5-Star Google Review", size=40, colour=GOLD_H, bold=True, leading=1.05)
    text(s, 64, 228, 860, 44, "— Automatically", size=40, colour=WHITE_H, bold=True, leading=1.05)
    rect(s, 64, 290, 64, 3, fill=GOLD_H)
    text(s, 64, 312, 820, 22,
         "The 3-Channel Google Maps Growth & Reputation Shield for Local Businesses",
         size=15.5, colour=WHITE_H, bold=True)
    text(s, 64, 338, 800, 16,
         "Built for local and service businesses of every kind — any industry, any team size.",
         size=10.5, colour=MUTED_H)
    pill(s, 64, 434, 296, 30, CARD_H, GOLD_H, 1.0)
    rect(s, 78, 447, 6, 6, fill=GOLD_H, radius=3)
    text(s, 90, 441, 260, 16, "Smart Pursuit Automation · Live Demo Ready",
         size=10, colour=CREAM_H, bold=True)
    footer(s, 1)

    # ══ 2 · Problem ══
    s = slide()
    header(s, "02 · THE HIDDEN REVENUE LEAK", "The Hidden Revenue Leak",
           "Three quiet problems costing local businesses customers every single week.")
    top, h, cw, gap = 192, 204, (832 - 40) / 3, 20
    for i, (num, stat, head, body) in enumerate(PROBLEMS):
        x = 64 + i * (cw + gap)
        rect(s, x, top, cw, h, CARD_H, LINE_H, 1, radius=10)
        rect(s, x + 1, top + 1, cw - 2, 3, fill=(GOLD_H if i == 0 else LINE_H))
        text(s, x + 18, top + 18, 60, 12, num, size=9, colour=GOLD_H, bold=True)
        text(s, x + 18, top + 33, 200, 38, stat, size=32, colour=WHITE_H, bold=True)
        text(s, x + 18, top + 80, cw - 36, 40, head, size=11.5, colour=CREAM_H, bold=True, leading=1.2)
        rect(s, x + 18, top + 127, 22, 2, fill=GOLD_H)
        text(s, x + 18, top + 138, cw - 36, 56, body, size=9.4, colour=MUTED_H, leading=1.30)
    rect(s, 64, top + h + 22, 832, 52, CARD_H, GOLD_H, 1, radius=10)
    icon_star(s, 91, top + h + 48, 13)
    text(s, 110, top + h + 32, 780, 14,
         "Net effect: you deliver great service — and Google never hears about it.",
         size=10.6, colour=CREAM_H, bold=True)
    text(s, 110, top + h + 50, 780, 14,
         "Every happy customer who walks out without reviewing is a future customer choosing a competitor.",
         size=9.2, colour=MUTED_H)
    footer(s, 2)

    # ══ 3 · Funnel ══
    s = slide()
    header(s, "03 · HOW IT WORKS", "How Our Smart Rating Funnel Works",
           "One 15-second tap decides where every customer lands — public Google glory, or a private conversation with you.")
    node_w, node_h, node_top, node_x = 356, 52, 186, (960 - 356) / 2
    rect(s, node_x, node_top, node_w, node_h, CARD2_H, GOLD_H, 1.2, radius=26)
    text(s, node_x, node_top + 11, node_w, 16, "Customer rates 1–5 stars in 15 seconds",
         size=12, colour=WHITE_H, bold=True, align=PP_ALIGN.CENTER)
    text(s, node_x, node_top + 30, node_w, 14, "No app · no login · one tap",
         size=8.6, colour=MUTED_H, align=PP_ALIGN.CENTER)

    down = lambda cx, t1, t2: [sh for sh in []]
    for cx, t1, t2 in ((480, node_top + node_h + 2, 268), (268, 272, 293), (692, 272, 293)):
        ar = s.shapes.add_shape(MSO_SHAPE.DOWN_ARROW, E(cx - 4), E(t1), E(8), E(t2 - t1))
        ar.fill.solid()
        ar.fill.fore_color.rgb = C(GOLD_H)
        ar.line.fill.background()
        ar.shadow.inherit = False
    line(s, 268, 270, 692, 270, LINE_H, 1.1)

    pw, ptop, ph = 408, 296, 152
    paths = [
        (GOLD_H, "PATH A", "4–5 STARS", "Straight to Google Maps",
         ["Redirects to their Google Maps review box",
          "Fresh 5-star signals lift local ranking",
          "One tap — the review box opens pre-loaded"],
         "Result: a new public 5-star review"),
        (RED_H, "PATH B", "1–3 STARS", "Private shield, owner alerted",
         ["Opens a private apology form and logs the issue",
          "Instant owner email alert fires immediately",
          "Recovered BEFORE it ever reaches Google"],
         "Result: the issue is fixed, Google never sees it"),
    ]
    for i, (accent, tag, stars, title, bullets, result) in enumerate(paths):
        x = 64 + i * (pw + 16)
        rect(s, x, ptop, pw, ph, CARD_H, LINE_H, 1, radius=10)
        rect(s, x + 1, ptop + 1, pw - 2, 3, fill=accent)
        pill(s, x + 18, ptop + 18, 78, 15, accent)
        text(s, x + 18, ptop + 20, 78, 12, tag, size=7.6, colour=SLATE_H, bold=True, align=PP_ALIGN.CENTER)
        text(s, x + 104, ptop + 18, 160, 12, stars, size=9.4, colour=accent, bold=True)
        text(s, x + 18, ptop + 42, pw - 36, 18, title, size=15, colour=WHITE_H, bold=True)
        by = ptop + 66
        for b in bullets:
            rect(s, x + 19.5, by + 4.0, 3.6, 3.6, fill=accent, radius=2)
            text(s, x + 32, by, pw - 54, 26, b, size=9.6, colour=MUTED_H, leading=1.3)
            by += 15.7
        rect(s, x + 18, ptop + ph - 32, pw - 36, 0.7, fill=LINE_H)
        text(s, x + 18, ptop + ph - 24, pw - 36, 12, result, size=8.4, colour=accent, bold=True)
    footer(s, 3)

    # ══ 4 · Channels ══
    s = slide()
    header(s, "04 · THREE CHANNELS, ONE SYSTEM",
           "3 Channels Working Together — Zero Missed Customers",
           "However a customer walks in, the ask still reaches them — at the counter, on WhatsApp, and in their inbox.")
    top, h, cw, gap = 190, 224, (832 - 40) / 3, 20
    chans = [
        ("portal", "Receptionist Front-Desk Portal",
         ["PIN-protected web console",
          "1-click pre-filled WhatsApp check-in",
          "Live dashboard: reviews, ratings, complaints",
          "Your receptionist needs zero training"]),
        ("qr", "Printable Counter QR Standee",
         ["Instant walk-in scans",
          "No app, no download, no login",
          "Print A5 once, use it every day",
          "Works for walk-ins and waiting-room guests"]),
        ("mail", "3-Touch Automated Email Follow-Up",
         ["+2 hours, Day 2, Day 5 smart reminders",
          "Auto-stops the moment they rate",
          "Never nags a customer twice",
          "Runs quietly in the background"]),
    ]
    for i, (kind, title, bullets) in enumerate(chans):
        x = 64 + i * (cw + gap)
        rect(s, x, top, cw, h, CARD_H, LINE_H, 1, radius=10)
        badge(s, x + 18, top + 18, 44, kind, GOLD_H)
        text(s, x + 18, top + 80, cw - 36, 40, title, size=13, colour=WHITE_H, bold=True, leading=1.2)
        rect(s, x + 18, top + 122, 26, 2, fill=GOLD_H)
        by = top + 136
        for b in bullets:
            rect(s, x + 19.5, by + 4.0, 3.6, 3.6, fill=GOLD_H, radius=2)
            text(s, x + 32, by, cw - 46, 20, b, size=9.3, colour=MUTED_H, leading=1.30)
            by += 22.2
    footer(s, 4)

    # ══ 5 · Compare ══
    s = slide()
    header(s, "05 · BEFORE vs AFTER", "Why Business Owners Love It",
           "Same customers. Same service quality. Completely different reputation trajectory.")
    top, half, hdr_h, row_h = 192, 416, 54, 54
    body_top, body_h = top + hdr_h, row_h * 3

    rect(s, 64, top, half, hdr_h, REDSOFT_H)
    rect(s, 64 + half, top, half, hdr_h, CARD2_H)
    for hx, accent, kicker, title in (
        (64, RED_H, "WITHOUT OUR SYSTEM", "Without Our System"),
        (64 + half, GOLD_H, "WITH SMART PURSUIT", "With Smart Pursuit"),
    ):
        rect(s, hx, top, half, 3, fill=accent)
        text(s, hx + 22, top + 13, half - 44, 12, kicker, size=8.2, colour=accent, bold=True)
        text(s, hx + 22, top + 30, half - 44, 18, title, size=14.5, colour=WHITE_H, bold=True)

    rect(s, 64 + half, body_top, half, body_h, fill=CARD_H)
    rect(s, 64, body_top, half, body_h, fill=REDSOFT_H)
    for r, (without, with_) in enumerate(COMPARE):
        ry = body_top + r * row_h
        if r:
            rect(s, 64, ry, 832, 0.7, fill=LINE_H)
        for col, (accent, label, positive) in enumerate(((RED_H, without, False), (GOLD_H, with_, True))):
            cx = 64 + col * half
            if positive:
                icon_check(s, cx + 22, ry + row_h / 2 - 4.5, 9.0, accent, 2.0)
            else:
                icon_cross(s, cx + 22, ry + row_h / 2 - 4.0, 7.6, accent, 1.9)
            text(s, cx + 42, ry + 15, half - 66, 40, label, size=9.8,
                 colour=(CREAM_H if positive else MUTED_H), leading=1.32)

    # frame + divider
    rect(s, 64, top, 832, hdr_h + body_h, None, LINE_H, 1.0)
    rect(s, 64 + half - 0.4, top, 0.8, hdr_h + body_h, fill=LINE_H)

    sy = body_top + body_h + 20
    rect(s, 64, sy, 832, 50, CARD_H, LINE_H, 1, radius=10)
    badge(s, 78, sy + 11, 28, "pin", GOLD_H)
    text(s, 112, sy + 10, 760, 14,
         "Net effect: same customers, same service — the reputation compounds instead of leaking.",
         size=10.4, colour=CREAM_H, bold=True)
    text(s, 112, sy + 28, 760, 14,
         "One is a hope that people review you. The other is a system that makes it happen.",
         size=9.0, colour=MUTED_H)
    footer(s, 5)

    # ══ 6 · ROI ══
    s = slide()
    header(s, "06 · REAL ROI MATH", "Real ROI Math — Pays for Itself With 1–2 Customers",
           "A small move up the Maps pack turns into an outsized move in the bank account.")
    top, h, gap = 246, 104, 24
    widths = [180, 168, 192, 220]
    xs = [64]
    for gw in widths[:-1]:
        xs.append(xs[-1] + gw + gap)
    for i, (big, label, note) in enumerate(ROI):
        x, cw = xs[i], widths[i]
        last = i == 3
        rect(s, x, top, cw, h, CARD2_H if last else CARD_H,
             GOLD_H if last else LINE_H, 1.2 if last else 1.0, radius=10)
        text(s, x + 12, top + 15, cw - 24, 24, big, size=20, colour=GOLD_H if last else WHITE_H, bold=True)
        text(s, x + 12, top + 46, cw - 24, 26, label, size=9.6, colour=CREAM_H, bold=True, leading=1.16)
        text(s, x + 12, top + 74, cw - 24, 26, note, size=8.4, colour=MUTED_H, leading=1.16)
        if not last:
            ar = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, E(x + cw + 6), E(top + 46), E(12), E(12))
            ar.fill.solid()
            ar.fill.fore_color.rgb = C(GOLD_H)
            ar.line.fill.background()
            ar.shadow.inherit = False

    cy = top + h + 26
    rect(s, 64, cy, 832, 54, CARD_H, GOLD_H, 1, radius=10)
    icon_star(s, 90, cy + 27, 14)
    text(s, 108, cy + 12, 770, 14,
         "One satisfied customer referred to Google is usually enough to cover the entire setup.",
         size=11, colour=CREAM_H, bold=True)
    text(s, 108, cy + 31, 770, 14,
         "Everything after that is margin. No ad spend, no monthly software tax.",
         size=9.4, colour=MUTED_H)
    text(s, 64, cy + 66, 832, 12,
         "Illustrative ranges for a typical local business with an active Google Business Profile.",
         size=7.8, colour=MUTED2_H)
    footer(s, 6)

    # ══ 7 · Pricing ══
    s = slide()
    header(s, "07 · PACKAGES", "Simple, Transparent Packages",
           "One-time setup. No lock-in. The Google profile and all customer data stay yours.")
    top, h, gap = 186, 272, 20
    cw = (832 - gap) / 2

    # Starter
    x = 64
    rect(s, x, top, cw, h, CARD_H, LINE_H, 1, radius=12)
    text(s, x + 20, top + 17, cw - 40, 12, "STARTER GROWTH ENGINE", size=8.6, colour=GOLD_H, bold=True)
    text(s, x + 20, top + 33, 236, 38,
         [("₹14,999", WHITE_H, True, 30), ("  / $299", MUTED_H, True, 13)], leading=1.0)
    text(s, x + 20, top + 74, 240, 14, "One-time setup", size=9.4, colour=CREAM_H, bold=True)
    text(s, x + cw - 130, top + 35, 110, 14, "₹24,999", size=10.5, colour=MUTED2_H, align=PP_ALIGN.RIGHT)
    line(s, x + cw - 130, top + 41.5, x + cw - 20, top + 41.5, MUTED2_H, 1.0)
    text(s, x + cw - 130, top + 52, 110, 12, "Regular price", size=7.6, colour=MUTED2_H, align=PP_ALIGN.RIGHT)
    rect(s, x + 20, top + 96, cw - 40, 0.8, fill=LINE_H)
    fy = top + 108
    for f in STARTER_FEATURES:
        icon_check(s, x + 21, fy + 0.5, 7.6, GOLD_H, 1.8)
        text(s, x + 37, fy, cw - 59, 26, f, size=9.5, colour=MUTED_H, leading=1.3)
        fy += 18.4
    rect(s, x + 20, top + h - 38, cw - 40, 0.7, fill=LINE_H)
    text(s, x + 20, top + h - 29, cw - 40, 12,
         "Best for owners who want one payment and no recurring cost.", size=8.4, colour=GOLD_H, bold=True)

    # Pro
    x = 64 + cw + gap
    rect(s, x, top, cw, h, CARD2_H, GOLD_H, 1.6, radius=12)
    pill(s, x + cw - 106, top + 13, 90, 17, GOLD_H)
    text(s, x + cw - 106, top + 16, 90, 12, "HANDS-FREE", size=7.2, colour=SLATE_H,
         bold=True, align=PP_ALIGN.CENTER)
    text(s, x + 20, top + 17, cw - 140, 12, "PRO HANDS-FREE EDITION", size=8.6, colour=GOLD_H, bold=True)
    text(s, x + 20, top + 33, 236, 38,
         [("₹19,999", WHITE_H, True, 30), ("  / $399 setup", MUTED_H, True, 13)], leading=1.0)
    text(s, x + 20, top + 74, cw - 40, 14, "plus ₹2,499/mo  ·  $49/mo care plan",
         size=9.4, colour=CREAM_H, bold=True)
    rect(s, x + 20, top + 96, cw - 40, 0.8, fill=LINE_H)
    fy = top + 108
    for i, f in enumerate(PRO_FEATURES):
        icon_check(s, x + 21, fy + 0.5, 7.6, GOLD_H, 1.8)
        text(s, x + 37, fy, cw - 59, 26, f, size=9.5,
             colour=(CREAM_H if i == 0 else MUTED_H), bold=(i == 0), leading=1.3)
        fy += 19.0

    bx = top + 182
    rect(s, x + 20, bx, cw - 40, 46, SLATE_H, LINE_H, 0.8, radius=8)
    text(s, x + 32, bx + 9, cw - 64, 12, "WHAT THE ₹2,499/mo COVERS", size=7.2, colour=GOLD_H, bold=True)
    text(s, x + 32, bx + 22, cw - 64, 22,
         "WhatsApp & SMS API usage, your monthly Maps ranking report, and priority support.",
         size=8.5, colour=MUTED_H, leading=1.26)
    rect(s, x + 20, top + h - 38, cw - 40, 0.7, fill=LINE_H)
    text(s, x + 20, top + h - 29, cw - 40, 12,
         "Best for owners who never want to touch the system.", size=8.4, colour=GOLD_H, bold=True)
    footer(s, 7)

    # ══ 8 · CTA ══
    s = slide()
    rect(s, 64, 62, 3, 12, fill=GOLD_H)
    text(s, 76, 61, 560, 12, "08 · ZERO-RISK FREE PILOT", size=8.5, colour=GOLD_H, bold=True)
    text(s, 64, 86, 832, 36, "Experience It Live at Your Front Desk", size=28, colour=WHITE_H, bold=True)
    text(s, 64, 122, 832, 36, "— 7-Day Free Pilot", size=28, colour=GOLD_H, bold=True)
    text(s, 64, 158, 802, 46,
         "We brand the portal, QR standee, and 3-touch review engine for your business in 24 hours. "
         "Test it with real customers for 7 days—only pay ₹14,999 ($299) once your team sees how "
         "effortlessly it runs.",
         size=10.6, colour=MUTED_H, leading=1.45)

    top, h, gap = 208, 124, 20
    cw = (832 - gap * 2) / 3
    steps = [
        ("DAY 1", "15-min custom setup",
         "We brand the portal, QR standee and review engine around your business."),
        ("DAYS 2–7", "Test live with your customers",
         "Send the 3-channel ask to real customers and watch the reviews land."),
        ("DAY 7", "Keep it forever for a one-time ₹14,999 ($299)",
         "No recurring software fee — the engine and all your data stay yours."),
    ]
    for i in range(2):
        x = 64 + i * (cw + gap)
        line(s, x + cw + 5, top + 19, x + cw + gap - 5, top + 19, LINE_H, 1.0)
    for i, (kicker, title, body) in enumerate(steps):
        x = 64 + i * (cw + gap)
        rect(s, x, top, cw, h, CARD2_H if i == 2 else CARD_H,
             GOLD_H if i == 2 else LINE_H, 1.2 if i == 2 else 1.0, radius=10)
        rect(s, x + 21.6, top + 14.6, 8.8, 8.8, fill=GOLD_H, radius=4.4)
        rect(s, x + 24.2, top + 17.2, 3.6, 3.6, fill=(CARD2_H if i == 2 else CARD_H), radius=1.8)
        text(s, x + 38, top + 13, cw - 56, 12, kicker, size=8.2, colour=GOLD_H, bold=True)
        text(s, x + 20, top + 36, cw - 40, 34, title, size=12.5, colour=WHITE_H, bold=True, leading=1.24)
        text(s, x + 20, top + 74, cw - 40, 40, body, size=9.3, colour=MUTED_H, leading=1.40)

    cy = top + h + 24
    rect(s, 64, cy, 832, 66, CARD_H, GOLD_H, 1, radius=12)
    badge(s, 80, cy + 14, 38, "chat", GOLD_H)
    text(s, 132, cy + 15, 700, 16, "Vamsi · Smart Pursuit Automation · Live Demo & Custom Setup",
         size=12, colour=WHITE_H, bold=True)
    text(s, 132, cy + 36, 700, 14,
         "Custom setup for any customer-facing business — live in 24 hours.",
         size=9.2, colour=MUTED_H)
    footer(s, 8)

    # core document properties
    prs.core_properties.title = "Turn Every Happy Customer Into a 5-Star Google Review — Automatically"
    prs.core_properties.author = "Smart Pursuit Automation"
    prs.core_properties.subject = "Google Review Engine — 3-Channel Google Maps Growth & Reputation Shield"

    prs.save(path)
    return path



# ─────────────────────────────────────────────────────────────
def main(argv=None):
    ap = argparse.ArgumentParser(description="Build the Google Review Engine sales deck.")
    ap.add_argument("--pdf-only", action="store_true")
    ap.add_argument("--pptx-only", action="store_true")
    args = ap.parse_args(argv)

    if not args.pptx_only:
        p = build_pdf()
        print(f"PDF  -> {p}  ({os.path.getsize(p)/1024:.1f} KB)")
    if not args.pdf_only:
        try:
            p = build_pptx()
            print(f"PPTX -> {p}  ({os.path.getsize(p)/1024:.1f} KB)")
        except ImportError:
            print("python-pptx not installed — skipped .pptx", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
