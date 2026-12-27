#!/usr/bin/env python3
"""
Build the Smart Pursuit Automation **one-page leave-behind** (A4 portrait).

    Google_Review_Engine_One_Pager.pdf    1 page, 595 x 842 pt == 210 x 297 mm

This is the document-format companion to the 16:9 slide deck: same brand, same
copy, condensed onto a single A4 sheet that can be emailed, printed and left on
a prospect's desk after the meeting.

It reuses the design system in build_deck.py (palette, fonts, measured-text
helpers, vector icons) and simply retargets that system from the 960x540 slide
grid to the A4 page grid.

Usage
-----
    pip install reportlab
    python3 sales/build_onepager.py
"""

from __future__ import annotations

import os

from reportlab.lib.colors import Color
from reportlab.pdfgen import canvas as pdfcanvas

import build_deck as bd

# ─────────────────────────────────────────────────────────────
# A4 portrait — 595.28 x 841.89 pt == 210 x 297 mm
# ─────────────────────────────────────────────────────────────
PW, PH = 595.28, 841.89
M = 44.0
CW = PW - 2 * M                      # 507.28

# Retarget the shared design system at the page instead of the slide. Every
# helper in build_deck.py reads W / H / M / CW from its module globals at call
# time, so rebinding them here is enough to repaint everything at A4.
bd.W, bd.H, bd.H_ = PW, PH, PH
bd.M, bd.CW = M, CW

txt, para, tw, fit = bd.txt, bd.para, bd.tw, bd.fit
card, rule, hline, bg = bd.card, bd.rule, bd.hline, bd.bg
CARD, CARD_2, LINE, GOLD, GOLD_LT = bd.CARD, bd.CARD_2, bd.LINE, bd.GOLD, bd.GOLD_LT
WHITE, CREAM, MUTED, MUTED_2, RED = bd.WHITE, bd.CREAM, bd.MUTED, bd.MUTED_2, bd.RED
F_REG, F_MED, F_BOLD, F_XB = bd.F_REG, bd.F_MED, bd.F_BOLD, bd.F_XB

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "Google_Review_Engine_One_Pager.pdf")


# ─────────────────────────────────────────────────────────────
# Page furniture
# ─────────────────────────────────────────────────────────────
def section(c, y, kicker):
    """Gold tick + tracked kicker + hairline rule to the right margin."""
    rule(c, M, y, 3, 11, GOLD)
    txt(c, M + 11, y - 1, kicker, F_BOLD, 7.6, GOLD, tracking=1.6)
    w = tw(kicker, F_BOLD, 7.6, 1.6)
    hline(c, M + 11 + w + 12, PW - M, y + 5, LINE, 0.7)
    return y + 19


def masthead(c):
    for i in range(5):
        bd.icon_star(c, M + 4 + i * 13, PH - 32, 4.2, GOLD)
    txt(c, M, 42, "SMART PURSUIT AUTOMATION", F_BOLD, 8.4, GOLD, tracking=2.1)
    txt(c, PW - M, 42, "ONE-PAGE OVERVIEW  ·  GOOGLE REVIEW ENGINE",
        F_MED, 7.2, MUTED_2, align="right", tracking=1.3)
    hline(c, M, PW - M, 60, LINE, 0.7)


# ─────────────────────────────────────────────────────────────
# The page
# ─────────────────────────────────────────────────────────────
def build_page(c):
    bg(c)

    c.setStrokeColor(GOLD)
    c.setStrokeAlpha(0.09)
    c.setLineWidth(1)
    c.circle(PW - 70, PH - 120, 190, stroke=1, fill=0)
    c.setStrokeAlpha(1)

    masthead(c)
    trace = []

    # ── headline ──
    lines = [("Turn Every Happy Customer", WHITE),
             ("Into a 5-Star Google Review", GOLD),
             ("— Automatically", WHITE)]
    size = min(fit(s_, F_XB, 25, CW) for s_, _ in lines)
    y = 72
    for s_, colour in lines:
        txt(c, M, y, s_, F_XB, size, colour)
        y += size * 1.10

    rule(c, M, y + 6, 54, 3, GOLD, radius=1.5)
    txt(c, M, y + 20,
        "The 3-Channel Google Maps Growth & Reputation Shield for Local Businesses",
        F_MED, 10.8, CREAM)
    cap = y + 35
    txt(c, M, cap,
        "Built for local and service businesses of every kind — any industry, any team size.",
        F_REG, 8.2, MUTED)

    GAP = 18          # between a block and the next section kicker
    gap = 9           # between cards in a row
    chw = (CW - gap * 2) / 3
    pw = (CW - 10) / 2

    # ── the problem ──
    y = section(c, cap + 26, "THE PROBLEM  ·  WHY GOOD BUSINESSES STAY INVISIBLE")
    chips = [
        ("70%+", "of local buyers pick one of the top 3 Google Maps results"),
        ("90%", "of happy customers leave without ever reviewing"),
        ("1", "public 1-star review can undo months of goodwill"),
    ]
    h = 52
    for i, (num, label) in enumerate(chips):
        x = M + i * (chw + gap)
        card(c, x, y, chw, h, CARD, LINE, 8)
        txt(c, x + 12, y + 8, num, F_XB, 16.5, GOLD)
        para(c, x + 12, y + 28, label, F_REG, 7.4, MUTED, maxw=chw - 24, leading=9.9)
    y += h
    trace.append(("problem", y))

    # ── how it works ──
    y = section(c, y + GAP, "HOW IT WORKS  ·  ONE 15-SECOND TAP DECIDES WHERE EVERY CUSTOMER LANDS")
    h = 86
    paths = [
        ("PATH A  ·  4–5 STARS", "Straight to Google Maps", GOLD,
         ["Map review box opens pre-loaded", "Fresh 5-star signals lift your Maps rank"], False),
        ("PATH B  ·  1–3 STARS", "Private shield, owner alerted", RED,
         ["Private apology form + instant owner email", "Recovered before it ever hits Google"], True),
    ]
    for i, (kicker_, title, colour, bullets, is_b) in enumerate(paths):
        x = M + i * (pw + 10)
        card(c, x, y, pw, h, CARD_2 if is_b else CARD, colour if is_b else LINE, 9,
             1.2 if is_b else 1.0)
        txt(c, x + 16, y + 11, kicker_, F_BOLD, 7.2, colour, tracking=1.2)
        txt(c, x + 16, y + 26, title, F_XB, fit(title, F_XB, 10.6, pw - 32), WHITE)
        by = y + 44
        for b in bullets:
            bd.icon_check(c, x + 20, PH - by - 3.4, 7.6, colour, 1.8)
            by = para(c, x + 31, by, b, F_REG, 7.6, MUTED, maxw=pw - 47, leading=10.4) + 3.4
    y += h
    trace.append(("paths", y))

    # ── three channels ──
    y = section(c, y + GAP, "THREE CHANNELS  ·  ZERO MISSED CUSTOMERS")
    h = 50
    chans = [
        (bd.icon_portal, "Front-Desk Portal", "PIN console · 1-click WhatsApp check-in"),
        (bd.icon_qr, "Counter QR Standee", "No app, no login — print once, scan daily"),
        (bd.icon_mail, "3-Touch Email Follow-Up", "+2 hours, Day 2, Day 5 — auto-stops on rating"),
    ]
    for i, (icon, name, note) in enumerate(chans):
        x = M + i * (chw + gap)
        card(c, x, y, chw, h, CARD, LINE, 8)
        icon(c, x + 15, PH - y - 17, 14, GOLD, 1.5)
        txt(c, x + 29, y + 10, name, F_XB, fit(name, F_XB, 7.8, chw - 38), WHITE)
        para(c, x + 12, y + 26, note, F_REG, 7.0, MUTED, maxw=chw - 24, leading=9.2)
    y += h
    trace.append(("channels", y))

    # ── packages ──
    y = section(c, y + GAP, "PACKAGES  ·  ONE-TIME SETUP, NO LOCK-IN, DATA STAYS YOURS")
    h = 100
    top = y

    # Starter
    x = M
    card(c, x, top, pw, h, CARD, LINE, 10)
    txt(c, x + 16, top + 10, "STARTER GROWTH ENGINE", F_BOLD, 7.4, GOLD, tracking=1.3)
    txt(c, x + 16, top + 23, "₹14,999", F_XB, 18, WHITE)
    txt(c, x + 16 + tw("₹14,999", F_XB, 18) + 6, top + 32, "/ $299", F_MED, 9.6, MUTED)
    txt(c, x + 16, top + 46, "One-time setup · no monthly software fee", F_MED, 7.6, CREAM)

    sx = x + pw - 16
    sw = tw("₹24,999", F_MED, 8.4)
    txt(c, sx, top + 25, "₹24,999", F_MED, 8.4, MUTED_2, align="right")
    c.setStrokeColor(MUTED_2)
    c.setLineWidth(0.9)
    c.line(sx - sw, PH - top - 28.4, sx, PH - top - 28.4)
    txt(c, sx, top + 36, "Regular price", F_REG, 6.6, MUTED_2, align="right")

    hline(c, x + 16, x + pw - 16, top + 60, LINE, 0.7)
    by = top + 67
    for f, kind in (("White-label front-desk portal", 0),
                    ("Counter QR standee + 3-touch follow-up", 0),
                    ("Private complaint shield included", 0)):
        bd.icon_check(c, x + 20, PH - by - 3.2, 7.2, GOLD, 1.8)
        txt(c, x + 30, by, f, F_REG, 7.3, MUTED)
        by += 10.0

    # Pro
    x = M + pw + 10
    card(c, x, top, pw, h, CARD_2, GOLD, 10, 1.4)
    txt(c, x + 16, top + 10, "PRO HANDS-FREE EDITION", F_BOLD, 7.4, GOLD, tracking=1.3)
    txt(c, x + 16, top + 23, "₹19,999", F_XB, 18, WHITE)
    txt(c, x + 16 + tw("₹19,999", F_XB, 18) + 6, top + 32, "/ $399 setup", F_MED, 9.6, MUTED)
    txt(c, x + 16, top + 46, "plus ₹2,499/mo  ·  $49/mo care plan", F_MED, 7.6, CREAM)

    c.setFillColor(GOLD)
    c.roundRect(x + pw - 80, PH - top - 22, 64, 12.5, 6.2, stroke=0, fill=1)
    txt(c, x + pw - 48, top + 11.5, "HANDS-FREE", F_BOLD, 6.0, bd.SLATE, align="center",
        tracking=0.7)

    hline(c, x + 16, x + pw - 16, top + 60, LINE, 0.7)
    by = top + 67
    for f, boldish in (("Everything in Starter, plus:", 1),
                       ("WhatsApp / SMS API + monthly Maps report", 0),
                       ("Priority support", 0)):
        bd.icon_check(c, x + 20, PH - by - 3.2, 7.2, GOLD, 1.8)
        txt(c, x + 30, by, f, F_MED if boldish else F_REG, 7.3, CREAM if boldish else MUTED)
        by += 10.0
    y = top + h
    trace.append(("pricing", y))

    # ── ROI strip ──
    y += 10
    h = 28
    card(c, M, y, CW, h, CARD_2, GOLD, 8, 1.0)
    bw = tw("₹25,000–₹1,00,000+", F_XB, 11)
    txt(c, M + 14, y + 8.5, "₹25,000–₹1,00,000+", F_XB, 11, GOLD)
    txt(c, M + 14 + bw + 8, y + 11,
        "extra revenue from a single setup — one or two happy customers cover it.",
        F_REG, 8.0, MUTED)
    y += h
    trace.append(("roi", y))

    # ── pilot + contact ──
    y += 10
    h = 102
    card(c, M, y, CW, h, CARD, GOLD, 10, 1.2)
    txt(c, M + 16, y + 10,
        "7-DAY FREE PILOT  ·  PAY NOTHING UNTIL YOUR TEAM SEES IT RUN",
        F_BOLD, 7.4, GOLD, tracking=1.4)
    h1 = "Experience It Live at Your Front Desk — 7-Day Free Pilot"
    txt(c, M + 16, y + 24, h1, F_XB, fit(h1, F_XB, 12.4, CW - 32), WHITE)
    para(c, M + 16, y + 43,
         "We brand the portal, QR standee and review engine in 24 hours — then you test it "
         "live with real customers for 7 days.",
         F_REG, 7.8, MUTED, maxw=CW - 32, leading=10.4)

    steps = [("Day 1", "15-min custom setup"),
             ("Days 2–7", "test live with your customers"),
             ("Day 7", "keep it forever for a one-time ₹14,999 ($299)")]

    def row_width(sz):
        w = 0
        for i, (day, what) in enumerate(steps):
            w += tw(day, F_BOLD, sz) + 3 + tw(what, F_REG, sz)
            if i < len(steps) - 1:
                w += 20
        return w

    ssz = 7.6
    while ssz > 5.6 and row_width(ssz) > CW - 32:
        ssz -= 0.2
    assert row_width(ssz) <= CW - 32, "timeline still too wide"
    sx2 = M + 16
    for i, (day, what) in enumerate(steps):
        txt(c, sx2, y + 69, day, F_BOLD, ssz, GOLD)
        sx2 += tw(day, F_BOLD, ssz) + 3
        txt(c, sx2, y + 69, what, F_REG, ssz, CREAM)
        sx2 += tw(what, F_REG, ssz)
        if i < len(steps) - 1:
            bd.arrow_right(c, sx2 + 5, sx2 + 14, y + 73, GOLD, 1.0, 3.2)
            sx2 += 20

    hline(c, M + 16, PW - M - 16, y + 82, LINE, 0.7)
    txt(c, M + 16, y + 88, "Vamsi · Smart Pursuit Automation · Live Demo & Custom Setup",
        F_BOLD, 8.2, WHITE)
    txt(c, PW - M - 16, y + 89, "Custom setup for any customer-facing business",
        F_REG, 7.0, MUTED, align="right")
    y += h
    trace.append(("pilot", y))

    # ── footer ──
    hline(c, M, PW - M, 797, LINE, 0.7)
    txt(c, M, 805, "SMART PURSUIT AUTOMATION  ·  GOOGLE REVIEW ENGINE",
        F_MED, 6.8, MUTED_2, tracking=1.1)
    txt(c, PW - M, 805, "Illustrative ranges · A4 one-pager · prices in ₹ and $",
        F_REG, 6.8, MUTED_2, align="right")

    if os.environ.get("ONEPAGER_TRACE"):
        for name, yy in trace:
            print(f"  {name:9s} bottom={yy:6.1f}")
    assert y <= 788, f"content overflows the page: bottom={y:.1f}"


# ─────────────────────────────────────────────────────────────
def build(path=OUT):
    bd.register_fonts()
    c = pdfcanvas.Canvas(path, pagesize=(PW, PH))
    c.setTitle("Google Review Engine — One-Page Overview")
    c.setAuthor("Smart Pursuit Automation")
    c.setSubject("3-Channel Google Maps Growth & Reputation Shield — A4 one-pager")
    c.setKeywords("google reviews, reputation, local business, smart pursuit automation")
    build_page(c)
    c.showPage()
    c.save()
    return path


def main():
    p = build()
    print(f"PDF  -> {p}  ({os.path.getsize(p) / 1024:.1f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
