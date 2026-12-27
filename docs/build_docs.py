#!/usr/bin/env python3
"""
Render docs/TECHNICAL_DOCUMENTATION.md to a designed A4 PDF.

    docs/TECHNICAL_DOCUMENTATION.pdf

A small, purpose-built Markdown renderer rather than a general converter: it
understands exactly the subset of Markdown this manual uses — headings,
paragraphs with **bold** / `code` / *italic*, bullet and numbered lists, pipe
tables, fenced code blocks, callouts (>) and rules — and lays them out with
ReportLab vectors so the output is sharp at any zoom and prints cleanly.

Notable behaviour
-----------------
  • Two-pass layout: pass 1 records which page each heading lands on, pass 2
    draws the table of contents with real page numbers ("Page 4 of 48" in the
    footer needs the total, which only pass 1 knows).
  • Tables repeat their header row when they break across pages, and never
    split a single row.
  • Code blocks shrink their monospace size until the longest line fits, so
    the ASCII diagrams in §1.3 are never clipped.
  • PDF outline (bookmarks) for every section and subsection.

Usage
-----
    pip install reportlab
    python3 docs/build_docs.py
"""

from __future__ import annotations

import os
import re
import sys

from reportlab.lib.colors import Color, HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as pdfcanvas

# ─────────────────────────────────────────────────────────────
# Page geometry — A4 portrait
# ─────────────────────────────────────────────────────────────
PW, PH = 595.28, 841.89
ML, MR = 56.0, 50.0
MT, MB = 74.0, 58.0
CW = PW - ML - MR

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "TECHNICAL_DOCUMENTATION.md")
OUT = os.path.join(HERE, "TECHNICAL_DOCUMENTATION.pdf")
FONT_DIR = os.path.join(HERE, "fonts")
DECK_FONTS = os.path.join(HERE, os.pardir, "sales", "fonts")

# ─────────────────────────────────────────────────────────────
# Palette — light, print-friendly version of the brand
# ─────────────────────────────────────────────────────────────
INK = HexColor("#0F172A")
BODY = HexColor("#28323F")
MUTED = HexColor("#5A6B82")
FAINT = HexColor("#8B9AAC")
RULE = HexColor("#D9E1EA")
BAND = HexColor("#EEF2F7")
BAND_2 = HexColor("#F7F9FC")
GOLD = HexColor("#F59E0B")
GOLD_DK = HexColor("#B45309")
CODE_BG = HexColor("#F4F7FA")
CODE_TX = HexColor("#1E2B3C")
NOTE_BG = HexColor("#FFF8EC")
NOTE_TX = HexColor("#6B5320")
WHITE = HexColor("#FFFFFF")
SLATE_BAND = HexColor("#0F172A")

F_R, F_SB, F_B, F_XB, F_M = "Inter-Regular", "Inter-SemiBold", "Inter-Bold", "Inter-ExtraBold", "DejaVuMono"

# Emoji and variation selectors that neither Inter nor DejaVu Mono can render.
# Substituted with glyph-compatible stand-ins so nothing prints as a tofu box.
SUBST = {
    "\u2b50": "\u2605",   # ⭐ → ★
    "\U0001F4F2": "\u00bb",  # 📲 → »
    "\ufe0f": "",          # variation selector 16
}

# Typography scale
BODY_SIZE = 9.4
BODY_LEAD = 14.4
CODE_MAX, CODE_MIN = 8.1, 5.4


def register_fonts() -> None:
    for name, path in (
        (F_R, os.path.join(DECK_FONTS, "Inter-Regular.ttf")),
        (F_SB, os.path.join(DECK_FONTS, "Inter-SemiBold.ttf")),
        (F_B, os.path.join(DECK_FONTS, "Inter-Bold.ttf")),
        (F_XB, os.path.join(DECK_FONTS, "Inter-ExtraBold.ttf")),
        (F_M, os.path.join(FONT_DIR, "DejaVuSansMono.ttf")),
    ):
        if not os.path.exists(path):
            raise SystemExit(f"missing font: {path}")
        pdfmetrics.registerFont(TTFont(name, path))


def clean(s: str) -> str:
    for a, b in SUBST.items():
        s = s.replace(a, b)
    return s


def sw(s: str, font: str, size: float) -> float:
    return pdfmetrics.stringWidth(clean(s), font, size)


# ─────────────────────────────────────────────────────────────
# Markdown parsing
# ─────────────────────────────────────────────────────────────
def parse(md: str) -> list[tuple]:
    blocks: list[tuple] = []
    lines = md.split("\n")
    i = 0
    n = len(lines)

    def is_list(t: str) -> bool:
        return bool(re.match(r"^([-*]|\d+\.)\s+", t))

    while i < n:
        raw = lines[i]
        s = raw.strip()

        if not s:
            i += 1
            continue

        if s.startswith("```"):
            lang = s[3:].strip()
            i += 1
            buf = []
            while i < n and not lines[i].strip().startswith("```"):
                buf.append(lines[i].rstrip("\n"))
                i += 1
            i += 1
            blocks.append(("code", "\n".join(buf), lang))
            continue

        if s.startswith("#### "):
            blocks.append(("h4", s[5:].strip()))
            i += 1
            continue
        if s.startswith("### "):
            blocks.append(("h3", s[4:].strip()))
            i += 1
            continue
        if s.startswith("## "):
            blocks.append(("h2", s[3:].strip()))
            i += 1
            continue
        if s.startswith("# "):
            blocks.append(("h1", s[2:].strip()))
            i += 1
            continue

        if s in ("---", "***", "___"):
            blocks.append(("hr",))
            i += 1
            continue

        if s.startswith("|"):
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append(lines[i].strip())
                i += 1
            blocks.append(("table", rows))
            continue

        if s.startswith(">"):
            buf = []
            while i < n and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip().lstrip(">").strip())
                i += 1
            blocks.append(("note", " ".join(x for x in buf if x)))
            continue

        if is_list(s):
            items: list[list] = []
            while i < n:
                t = lines[i]
                st = t.strip()
                if not st:
                    j = i + 1
                    while j < n and not lines[j].strip():
                        j += 1
                    if j < n and is_list(lines[j].strip()):
                        i = j
                        continue
                    break
                m = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)$", t)
                if m:
                    items.append([len(m.group(1)), m.group(2), m.group(3)])
                    i += 1
                elif items and t.startswith((" ", "\t")):
                    items[-1][2] += " " + st          # indented continuation
                    i += 1
                else:
                    break
            blocks.append(("list", [tuple(x) for x in items]))
            continue

        # paragraph
        buf = [s]
        i += 1
        while i < n:
            st = lines[i].strip()
            if not st or st.startswith(("#", "|", "```", ">")) or is_list(st) or st in ("---", "***"):
                break
            buf.append(st)
            i += 1
        blocks.append(("p", " ".join(buf)))

    return blocks


TOKEN_RE = re.compile(r"(\*\*.+?\*\*|`[^`]+`|\*[^*\s][^*]*\*)")


def heading_runs(text: str, size: float, base_font: str, color: Color) -> list[tuple]:
    """Inline markup for headings: **bold**, `mono` emphasis, *muted*."""
    return _inline(text, base_font, size, color)


def runs_width(runs: list[tuple]) -> float:
    return sum(pdfmetrics.stringWidth(t, f, s) for t, f, s, _ in runs)


def _inline(text: str, base_font: str, size: float, color: Color) -> list[tuple]:
    """Recursive inline parser: **bold** may itself contain `code` or *italic*."""
    out = []
    for part in TOKEN_RE.split(clean(text)):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            out.extend(_inline(part[2:-2], F_B, size, INK if color is BODY else color))
        elif part.startswith("`") and part.endswith("`") and len(part) > 2:
            out.append((part[1:-1], F_M, size * 0.92, GOLD_DK))
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            out.append((part[1:-1], base_font, size, MUTED))
        else:
            out.append((part, base_font, size, color))
    return out


def runs_of(text: str, size: float = BODY_SIZE, color: Color = BODY) -> list[tuple]:
    """Inline markup → list of (text, font, size, colour) runs."""
    return _inline(text, F_R, size, color)


def plain(text: str) -> str:
    return clean(TOKEN_RE.sub(lambda m: m.group(1).strip("*`"), text))


def words_of(runs: list[tuple]) -> list[tuple]:
    """Split runs into words, remembering whether a space preceded each one.

    Without the `glue` flag a run boundary inside a sentence ("**PIN screen**, not")
    would insert a gap before the comma.
    """
    out = []
    space_before = True
    for text, font, size, color in runs:
        for piece in re.split(r"(\s+)", text):
            if not piece:
                continue
            if piece.isspace():
                space_before = True
                continue
            out.append((piece, font, size, color, not space_before))
            space_before = False
    return out


def chop(word: str, font: str, size: float, maxw: float) -> list[str]:
    """Hard-split an unbreakable token (a URL, a long identifier) to fit maxw."""
    out, cur = [], ""
    for ch in word:
        if pdfmetrics.stringWidth(cur + ch, font, size) > maxw and cur:
            out.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        out.append(cur)
    return out or [word]


def layout_lines(words: list[tuple], maxw: float, break_words: bool = False) -> list[list[tuple]]:
    if break_words:
        expanded = []
        for w in words:
            if pdfmetrics.stringWidth(w[0], w[1], w[2]) > maxw:
                for piece in chop(w[0], w[1], w[2], maxw):
                    expanded.append((piece, w[1], w[2], w[3], w[4]))
            else:
                expanded.append(w)
        words = expanded

    lines: list[list[tuple]] = []
    cur: list[tuple] = []
    curw = 0.0
    for w in words:
        ww = pdfmetrics.stringWidth(w[0], w[1], w[2])
        glue = w[4]
        gap = 0.0 if (not cur or glue) else cur[-1][2] * 0.30
        if cur and not glue and curw + gap + ww > maxw:
            lines.append(cur)
            cur = [w]
            curw = ww
        else:
            cur.append(w)
            curw += gap + ww
    if cur:
        lines.append(cur)
    return lines


# ─────────────────────────────────────────────────────────────
# Renderer
# ─────────────────────────────────────────────────────────────
class Doc:
    def __init__(self, c, toc_map=None, total_pages=None):
        self.c = c
        self.toc_map = toc_map or {}
        self.total_pages = total_pages or 0
        self.page = 0
        self.y = MT
        self.section = ""
        self.order: list[tuple[int, str]] = []   # (level, title) in document order
        self.pages: dict[str, int] = {}          # title -> page number
        self._hk = 0                             # PDF bookmark counter
        self.warnings: list[str] = []
        self.cover_done = False

    # ── primitives ──────────────────────────────────────────
    def text(self, x, top, s, font=F_R, size=BODY_SIZE, color=BODY, align="left", tracking=0.0):
        s = clean(s)
        if not s:
            return 0.0
        w = sw(s, font, size) + (tracking * (len(s) - 1) if tracking and len(s) > 1 else 0)
        if align == "center":
            x -= w / 2
        elif align == "right":
            x -= w
        to = self.c.beginText(x, (PH - top) - size * 0.735)
        to.setFont(font, size)
        to.setFillColor(color)
        to.setCharSpace(tracking or 0)
        to.textOut(s)
        self.c.drawText(to)
        return w

    def rich(self, x, top, runs, maxw=None, leading=BODY_LEAD):
        maxw = maxw or (PW - MR - x)
        lines = layout_lines(words_of(runs), maxw)
        y = top
        for line in lines:
            self.draw_line(x, y, line)
            y += leading
        return y

    def inline_line(self, x, top, text, size, base_font, color):
        runs = heading_runs(text, size, base_font, color)
        cx = x
        for t, font, sz, col in runs:
            self.text(cx, top, t, font, sz, col)
            cx += pdfmetrics.stringWidth(t, font, sz)
        return cx - x

    @staticmethod
    def _boldify(line):
        return [(w, F_SB, sz, INK, g) for w, _f, sz, _c, g in line]

    def draw_line(self, x, top, line):
        """Draw one laid-out line, honouring the glue flags."""
        cx = x
        prev = None
        for word, font, size, color, glue in line:
            if prev is not None and not glue:
                cx += prev * 0.30
            self.text(cx, top, word, font, size, color)
            cx += pdfmetrics.stringWidth(word, font, size)
            prev = size
        return cx - x

    def rect(self, x, top, w, h, fill, stroke=None, lw=0.6, radius=0):
        c = self.c
        if fill is not None:
            c.setFillColor(fill)
        if stroke is not None:
            c.setStrokeColor(stroke)
            c.setLineWidth(lw)
        if radius:
            c.roundRect(x, PH - top - h, w, h, radius,
                        stroke=1 if stroke is not None else 0,
                        fill=1 if fill is not None else 0)
        else:
            c.rect(x, PH - top - h, w, h,
                   stroke=1 if stroke is not None else 0,
                   fill=1 if fill is not None else 0)

    def hline(self, x1, x2, top, color=RULE, lw=0.6, dash=None):
        c = self.c
        c.setStrokeColor(color)
        c.setLineWidth(lw)
        if dash:
            c.setDash(*dash)
        c.line(x1, PH - top, x2, PH - top)
        c.setDash()

    # ── page furniture ──────────────────────────────────────
    def new_page(self, furniture=True):
        if self.page:
            self.c.showPage()
        self.page += 1
        self.y = MT
        if furniture:
            self.header()
        self.bookmark_anchor = f"p{self.page}"

    def header(self):
        self.text(ML, 36, "TECHNICAL ARCHITECTURE & ONBOARDING MANUAL", F_SB, 6.5, FAINT, tracking=1.1)
        if self.section:
            self.text(PW - MR, 36, self.section.upper(), F_SB, 6.5, FAINT, align="right", tracking=1.1)
        self.hline(ML, PW - MR, 45, RULE, 0.6)

    def footer(self):
        self.hline(ML, PW - MR, PH - 44, RULE, 0.6)
        self.text(ML, PH - 39, "Smart Pursuit Automation  ·  review-engine/  ·  v2.0.0", F_R, 6.6, FAINT)
        total = self.total_pages or self.page
        self.text(PW - MR, PH - 39, f"Page {self.page} of {total}", F_R, 6.6, FAINT, align="right")

    def ensure(self, h):
        if self.y + h > PH - MB:
            self.footer()
            self.new_page()

    # ── cover ───────────────────────────────────────────────
    def cover(self):
        c = self.c
        self.page += 1
        band = 262
        self.rect(0, 0, PW, band, SLATE_BAND)
        c.setStrokeColor(GOLD)
        c.setLineWidth(2.2)
        c.line(0, PH - band, PW, PH - band)
        # soft gold bloom, top right
        for step in range(20, 0, -1):
            c.setFillColor(GOLD)
            c.setFillAlpha(0.012)
            c.circle(PW - 70, PH - 40, 34 + step * 13, stroke=0, fill=1)
        c.setFillAlpha(1)

        self.text(ML, 58, "SMART PURSUIT AUTOMATION", F_B, 7.6, GOLD, tracking=2.4)
        self.text(ML, 78, "Technical Architecture,", F_XB, 25, WHITE)
        self.text(ML, 108, "API & Client Onboarding Manual", F_XB, 25, WHITE)
        self.hline(ML, ML + 64, 146, GOLD, 2.6)
        self.text(ML, 160, "Automated Google Review & Reputation Engine", F_SB, 12.5, GOLD)
        self.text(ML, 180, "review-engine/  ·  Code.gs  ·  portal.html  ·  rate.html  ·  qr-poster.html",
                  F_R, 8.4, HexColor("#9FB0C7"))

        # abstract
        abstract = ("A production reference for the zero-cost Google Review Engine: how the "
                    "GitHub Pages front end, the Apps Script backend and the Sheets data store fit "
                    "together, every endpoint and helper function, the database schema and status "
                    "state machine, a ten-minute client onboarding runbook, the trial-and-handover "
                    "protocol, the real quota and security limits, and a symptom-to-fix matrix.")
        self.rich(ML, 296, runs_of(abstract, 9.6, BODY), maxw=CW, leading=15.2)

        # meta table
        meta = [
            ("Document", "Technical Architecture, API & Client Onboarding Manual"),
            ("System", "Automated Google Review & Reputation Engine v2.0.0"),
            ("Repository", "vamsy16/Smart-Pursuit-Automation"),
            ("Scope", "review-engine/ — 6 files, documented end to end"),
            ("Audience", "Agency operators deploying for a client; engineers maintaining the system"),
            ("Infrastructure cost", "₹0 / $0 per month (GitHub Pages + Apps Script + Sheets free tiers)"),
            ("Status", "Production — deployed for Pydimamba Reading Hall"),
        ]
        top = 400
        self.hline(ML, PW - MR, top, RULE, 0.8)
        y = top + 10
        for k, v in meta:
            self.text(ML, y, k.upper(), F_SB, 6.8, FAINT, tracking=1.0)
            yy = self.rich(ML + 118, y - 1.2, runs_of(v, 9.0, BODY), maxw=CW - 118, leading=12.6)
            y = max(yy, y + 12.6) + 7.6
            self.hline(ML, PW - MR, y - 3, RULE, 0.5)

        # highlights strip
        strip = 596
        self.rect(ML, strip, CW, 56, BAND, None, radius=4)
        cells = [("8", "sections"), ("6", "files documented"), ("25", "functions documented"),
                 ("₹0", "monthly cost")]
        cw = CW / 4
        for i, (big, label) in enumerate(cells):
            cx = ML + i * cw + 16
            self.text(cx, strip + 12, big, F_XB, 17, GOLD_DK)
            self.text(cx, strip + 38, label.upper(), F_SB, 6.6, MUTED, tracking=0.9)

        note = ("Every statement here is derived from the committed source; where the code has a "
                "sharp edge it is documented rather than smoothed over (see §7). Regenerate this PDF "
                "with docs/build_docs.py after editing the Markdown.")
        self.rich(ML, strip + 80, runs_of(note, 8.6, MUTED), maxw=CW, leading=13.2)

        self.hline(ML, PW - MR, PH - 78, RULE, 0.8)
        self.text(ML, PH - 70, "Generated from review-engine/  ·  A4  ·  vector PDF", F_R, 7.0, FAINT)
        self.text(PW - MR, PH - 70, "Confidential — prepared for client delivery", F_R, 7.0, FAINT, align="right")

    # ── table of contents ───────────────────────────────────
    def toc(self):
        self.new_page()
        self.y = 64
        self.text(ML, self.y, "CONTENTS", F_B, 7.6, GOLD_DK, tracking=2.0)
        self.y += 18
        self.text(ML, self.y, "What this manual covers", F_XB, 20, INK)
        self.y += 26
        self.hline(ML, PW - MR, self.y, RULE, 0.8)
        self.y += 18

        # group subsections under their section so the TOC fits on one page in two columns
        groups: list[list] = []
        for level, title in self.order:
            if level == 2:
                groups.append([title, []])
            elif groups:
                groups[-1][1].append(title)

        def leader(x1, x2, y, color):
            if x2 <= x1:
                return
            self.c.setFillColor(color)
            x = x1
            while x < x2:
                self.c.circle(x, PH - y - 4.6, 0.36, stroke=0, fill=1)
                x += 3.4

        for title, subs in groups:
            if self.y + 34 > PH - MB:
                self.footer()
                self.new_page()
                self.y = 64
            num, _, rest = title.partition(" ")
            num = num.rstrip(".")
            rest = plain(rest)
            self.text(ML, self.y + 1, num.zfill(2), F_XB, 10.5, GOLD_DK)
            self.text(ML + 26, self.y, rest, F_XB, 10.5, INK)
            pg = str(self.pages.get(title, 0) or "—")
            pw_ = sw(pg, F_SB, 8.6)
            self.text(PW - MR, self.y + 1.6, pg, F_SB, 8.6, MUTED, align="right")
            leader(ML + 26 + sw(rest, F_XB, 10.5) + 10, PW - MR - pw_ - 8, self.y,
                   HexColor("#C9D4E0"))
            self.y += 16

            col_w = (CW - 26 - 14) / 2
            half = (len(subs) + 1) // 2
            cols = (subs[:half], subs[half:])
            for row in range(max((len(c) for c in cols), default=0)):
                if self.y + 13 > PH - MB:
                    self.footer()
                    self.new_page()
                    self.y = 64
                for ci, col in enumerate(cols):
                    if row >= len(col):
                        continue
                    raw = col[row]
                    sub = plain(raw)
                    pg2 = str(self.pages.get(raw, 0) or "—")
                    x = ML + 26 + ci * (col_w + 14)
                    self.text(x, self.y, sub, F_R, 7.8, MUTED)
                    pw2 = sw(pg2, F_R, 7.4)
                    self.text(x + col_w, self.y + 0.6, pg2, F_R, 7.4, FAINT, align="right")
                    leader(x + sw(sub, F_R, 7.8) + 6, x + col_w - pw2 - 5, self.y,
                           HexColor("#DDE4EC"))
                self.y += 12.4
            self.y += 4

    # ── headings ────────────────────────────────────────────
    def h2(self, title):
        if self.page == 1:
            self.new_page()
        else:
            self.footer()
            self.new_page()
        num, _, rest = title.partition(" ")
        if not num.rstrip(".").isdigit():
            num, rest = "", title
        self.section = title
        self.y = 74
        if num:
            self.text(ML, self.y, num.rstrip(".").zfill(2), F_XB, 26, GOLD)
            self.text(ML + 42, self.y + 4, "SECTION", F_B, 7.2, FAINT, tracking=1.8)
        size = 19.5
        avail = CW - (46 if num else 0)
        while runs_width(heading_runs(rest, size, F_XB, INK)) > avail and size > 13:
            size -= 0.5
        self.inline_line(ML + (46 if num else 0), self.y + 14, rest, size, F_XB, INK)
        self.y += 52 if size > 16 else 46
        self.hline(ML, PW - MR, self.y, INK, 1.4)
        self.y += 20
        self.pages.setdefault(title, self.page)
        self._hk += 1
        key = f"h{self._hk}"
        self.c.bookmarkPage(key)
        self.c.addOutlineEntry(f"{num.rstrip('.') + '. ' if num else ''}{plain(rest)}", key, level=0, closed=False)

    def h3(self, title):
        self.ensure(70)
        self.y += 10
        num = ""
        rest = title
        m = re.match(r"^(\d+(?:\.\d+)+)\s+(.*)$", title)
        if m:
            num, rest = m.group(1), m.group(2)
        self.c.setFillColor(GOLD)
        self.c.rect(ML, PH - self.y - 8.4, 3.2, 8.4, stroke=0, fill=1)
        if num:
            self.text(ML + 11, self.y - 2.2, num, F_SB, 8.0, GOLD_DK, tracking=0.4)
            off = sw(num, F_SB, 8.0) + 18
        else:
            off = 11
        size = 11.6
        while runs_width(heading_runs(rest, size, F_B, INK)) > CW - off and size > 8.5:
            size -= 0.3
        self.inline_line(ML + off, self.y, rest, size, F_B, INK)
        self.y += 20
        self.pages.setdefault(title, self.page)
        self._hk += 1
        key = f"h{self._hk}"
        self.c.bookmarkPage(key)
        self.c.addOutlineEntry(plain(num + " " + rest if num else rest), key, level=1, closed=False)

    def h4(self, title):
        self.ensure(50)
        self.y += 6
        self.inline_line(ML, self.y, title, 9.4, F_SB, INK)
        self.y += 15

    # ── body blocks ─────────────────────────────────────────
    def para(self, text):
        runs = runs_of(text)
        lines = layout_lines(words_of(runs), CW)
        h = len(lines) * BODY_LEAD
        self.ensure(min(h, BODY_LEAD * 3))
        self.y = self.rich(ML, self.y, runs, maxw=CW) + 7.4

    def bullets(self, items):
        counters: dict[int, int] = {}
        for indent, marker, text in items:
            level = 0 if indent < 2 else 1
            x = ML + (0 if level == 0 else 18)
            runs = runs_of(text)
            maxw = CW - (12 if level == 0 else 30)
            lines = layout_lines(words_of(runs), maxw)
            h = len(lines) * 13.8
            self.ensure(min(h, 13.8 * 3))
            if re.match(r"^\d+\.$", marker):
                counters[level] = counters.get(level, 0) + 1
                if not items or True:
                    pass
                self.text(x + 11, self.y, f"{counters[level]}.", F_SB, BODY_SIZE, GOLD_DK,
                          align="right")
            else:
                if level == 0:
                    self.c.setFillColor(GOLD)
                    self.c.circle(x + 4.4, PH - self.y - 4.4, 2.0, stroke=0, fill=1)
                else:
                    self.c.setFillColor(FAINT)
                    self.c.circle(x + 5.0, PH - self.y - 4.6, 1.4, stroke=0, fill=1)
            self.rich(x + 13, self.y, runs, maxw=maxw, leading=13.8)
            self.y += h + 3.2
        self.y += 4

    def code(self, body, lang=""):
        lines = body.split("\n")
        width = CW - 20
        longest = max((sw(l, F_M, 10) for l in lines), default=0)
        size = CODE_MAX
        while size > CODE_MIN and longest * size / 10 > width:
            size -= 0.1
        if longest * size / 10 > width:
            self.warnings.append(f"code block still too wide at {size:.1f}pt: {plain(lines[0])[:50]!r}")
        lead = size * 1.42
        pad = 8.0
        full_h = len(lines) * lead + pad * 2

        # Keep the block whole when it fits on one page: break first, then draw.
        if self.y + full_h > PH - MB and full_h <= (PH - MB - MT):
            self.footer()
            self.new_page()

        x0 = ML
        i = 0
        while i < len(lines):
            avail = PH - MB - self.y
            room = max(0, int((avail - 2 * pad) // lead))
            if room < 2:
                self.footer()
                self.new_page()
                avail = PH - MB - self.y
                room = max(1, int((avail - 2 * pad) // lead))
            chunk = lines[i:i + room]
            h = len(chunk) * lead + pad * 2 + 2
            self.rect(x0, self.y, CW, h, CODE_BG, None)
            self.rect(x0, self.y, 2.4, h, GOLD, None)
            ty = self.y + pad + size * 0.9
            for line in chunk:
                self.text(x0 + 11, ty, line if line else " ", F_M, size, CODE_TX)
                ty += lead
            self.y += h
            i += len(chunk)
            if i < len(lines):
                self.footer()
                self.new_page()
                self.y += 6
        self.y += 8

    def note(self, text):
        runs = runs_of(text, 9.0, NOTE_TX)
        lines = layout_lines(words_of(runs), CW - 28)
        h = len(lines) * 13.4 + 16
        self.ensure(h + 4)
        self.rect(ML, self.y, CW, h, NOTE_BG, None, radius=3)
        self.rect(ML, self.y, 2.6, h, GOLD, None)
        yy = self.y + 8
        for line in lines:
            self.draw_line(ML + 16, yy, line)
            yy += 13.4
        self.y += h + 9

    def table(self, raw_rows):
        # drop the |---| separator row
        rows = []
        for r in raw_rows:
            if re.match(r"^\|[\s:|-]+\|?$", r):
                continue
            cells = [c.strip() for c in r.strip().strip("|").split("|")]
            rows.append(cells)
        if not rows:
            return
        ncols = max(len(r) for r in rows)
        rows = [r + [""] * (ncols - len(r)) for r in rows]

        pad_x, pad_y = 5.2, 4.0
        # natural widths → compressed weights → normalised to the content width
        natural = [0.0] * ncols
        for ri0, r in enumerate(rows):
            f0 = F_SB if ri0 == 0 else F_R
            for i, cell in enumerate(r):
                natural[i] = max(natural[i],
                                 min(sw(plain(cell), f0, 8.0) + 2 * pad_x + 8, 300))
        weights = [max(n, 46) ** 0.72 for n in natural]
        tot = sum(weights)
        widths = [max(46.0, CW * w / tot) for w in weights]
        scale = CW / sum(widths)
        widths = [w * scale for w in widths]

        # A cell cannot break mid-word, so every column needs at least the width of
        # its longest single word. Enforce that, then re-share the remaining space.
        minw = []
        for ci in range(ncols):
            widest = 0.0
            for ri2, r in enumerate(rows):
                f = F_SB if ri2 == 0 else F_R
                for wd in plain(r[ci]).split():
                    widest = max(widest, pdfmetrics.stringWidth(wd, f, 8.0))
            minw.append(min(widest + 2 * pad_x + 4.0, CW * 0.40))
        for _ in range(12):
            short = [i for i in range(ncols) if widths[i] < minw[i] - 0.4]
            if not short:
                break
            for i in short:
                widths[i] = minw[i]
            rest_idx = [i for i in range(ncols) if i not in short]
            fixed_sum = sum(widths[i] for i in short)
            free_sum = sum(widths[i] for i in rest_idx) or 1.0
            target = CW - fixed_sum
            if target <= 0:
                break
            k = target / free_sum
            for i in rest_idx:
                widths[i] *= k
        if sum(widths) > CW + 0.5:
            widths = [w * CW / sum(widths) for w in widths]

        def row_lines(r):
            out = []
            for i, cell in enumerate(r):
                f = F_SB if r is rows[0] else F_R
                rr = runs_of(cell, 7.9)
                out.append(layout_lines(words_of(rr), widths[i] - 2 * pad_x, break_words=True))
            return out

        head_lines = row_lines(rows[0])
        head_h = max(len(l) for l in head_lines) * 10.4 + 2 * pad_y

        self.ensure(head_h + 30)
        y_start = self.y

        def draw_vlines(y0, y1):
            self.c.setStrokeColor(HexColor("#E9EEF4"))
            self.c.setLineWidth(0.5)
            xv = ML
            for wv in widths[:-1]:
                xv += wv
                self.c.line(xv, PH - y0, xv, PH - y1)

        def draw_header(y):
            self.rect(ML, y, CW, head_h, BAND, None)
            self.hline(ML, (ML + CW), y + head_h, HexColor("#C3CFDC"), 0.7)
            x = ML
            for i, cell in enumerate(rows[0]):
                yy = y + pad_y + 7.6
                for line in head_lines[i]:
                    self.draw_line(x + pad_x, yy, self._boldify(line))
                    yy += 10.4
                x += widths[i]
            draw_vlines(y, y + head_h)
            return y + head_h

        self.y = draw_header(self.y)

        for ri, r in enumerate(rows[1:]):
            cell_lines = row_lines(r)
            rh = max(len(l) for l in cell_lines) * 10.4 + 2 * pad_y
            if self.y + rh > PH - MB:
                self.footer()
                self.new_page()
                self.y = draw_header(self.y)
            if ri % 2 == 1:
                self.rect(ML, self.y, CW, rh, BAND_2, None)
            x = ML
            for i, cell in enumerate(r):
                yy = self.y + pad_y + 7.4
                for line in cell_lines[i]:
                    self.draw_line(x + pad_x, yy, line)
                    yy += 10.4
                x += widths[i]
            self.hline(ML, ML + CW, self.y + rh, HexColor("#E4EAF1"), 0.5)
            draw_vlines(self.y, self.y + rh)
            self.y += rh

        self.y += 10

    def hr(self):
        if self.y > MT + 8:
            self.hline(ML, PW - MR, self.y + 4, RULE, 0.8)
            self.y += 14

    # ── driver ──────────────────────────────────────────────
    def run(self, blocks):
        self.cover()
        # The cover reproduces the front matter (title, subtitle, meta table, note),
        # so everything before the first "## " heading is intentionally skipped.
        first_h2 = next((i for i, b in enumerate(blocks) if b[0] == "h2"), len(blocks))
        blocks = blocks[first_h2:]
        # locate the Contents section and replace it with a generated TOC
        out = []
        i = 0
        while i < len(blocks):
            b = blocks[i]
            if b[0] == "h2" and b[1].strip().lower() == "contents":
                out.append(("toc",))
                i += 1
                while i < len(blocks) and blocks[i][0] not in ("h2",):
                    i += 1
                continue
            out.append(b)
            i += 1

        # The TOC lists sections that have not been laid out yet, so its full length has
        # to be known up front — otherwise pass 1 and pass 2 paginate differently and every
        # recorded page number is off by the height of the TOC.
        self.order = [(2 if b[0] == "h2" else 3, b[1]) for b in out if b[0] in ("h2", "h3")]
        self.pages = dict(self.toc_map.get("_pages") or {})

        for b in out:
            kind = b[0]
            if kind == "h1":
                continue  # cover carries the title
            if kind == "h2":
                self.h2(b[1])
            elif kind == "h3":
                self.h3(b[1])
            elif kind == "h4":
                self.h4(b[1])
            elif kind == "p":
                self.para(b[1])
            elif kind == "list":
                self.bullets(b[1])
            elif kind == "code":
                self.code(b[1], b[2] if len(b) > 2 else "")
            elif kind == "note":
                self.note(b[1])
            elif kind == "table":
                self.table(b[1])
            elif kind == "hr":
                self.hr()
            elif kind == "toc":
                self.toc()
        self.footer()


def render(path, toc_map=None, total_pages=None):
    c = pdfcanvas.Canvas(path, pagesize=(PW, PH))
    c.setTitle("Technical Architecture, API & Client Onboarding Manual")
    c.setAuthor("Smart Pursuit Automation")
    c.setSubject("Google Review Engine — architecture, API, schema, onboarding and operations")
    c.setKeywords("apps script, google sheets, github pages, review engine, onboarding, runbook")
    c.showOutline()
    doc = Doc(c, toc_map=toc_map, total_pages=total_pages)
    doc.run(parse(open(SRC, encoding="utf-8").read()))
    c.showPage()
    c.save()
    return doc


def main() -> int:
    register_fonts()
    tmp = "/tmp/_docs_pass1.pdf"
    d1 = render(tmp)
    d2 = render(OUT, toc_map={"_pages": dict(d1.pages)}, total_pages=d1.page)
    for w in dict.fromkeys(d2.warnings):
        print("WARN:", w, file=sys.stderr)
    drifted = [t for t in d1.pages if d1.pages[t] != d2.pages.get(t)]
    if drifted:
        print(f"WARNING: pagination drifted in pass 2 for {len(drifted)} heading(s): "
              f"{drifted[:3]}", file=sys.stderr)
    print(f"PDF  -> {OUT}  ({os.path.getsize(OUT) / 1024:.1f} KB, {d1.page} pages, "
          f"{len(d2.pages)} headings)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
