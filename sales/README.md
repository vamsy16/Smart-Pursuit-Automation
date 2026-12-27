# Sales Deck — Google Review Engine

The 8-slide executive pitch deck used in face-to-face sales conversations with local
and service businesses of any industry — no niche lists, no city references, so the same
deck works for every prospect.

There is also a **one-page A4 leave-behind** for when a slide deck is the wrong shape:
it carries the same copy (problem → mechanism → channels → pricing → ROI → pilot CTA)
on a single sheet you can email as a PDF or leave behind after the meeting.

| File | What it is |
|---|---|
| [`Google_Review_Engine_Pitch_Deck.pdf`](./Google_Review_Engine_Pitch_Deck.pdf) | **The deck.** 8 slides, 16:9 (13.333 × 7.5 in), fully vector — sharp on a laptop, a tablet, or a projector. |
| [`Google_Review_Engine_Pitch_Deck.pptx`](./Google_Review_Engine_Pitch_Deck.pptx) | Editable PowerPoint source with the same 8 slides, so copy or pricing can be changed on the fly. |
| [`Google_Review_Engine_One_Pager.pdf`](./Google_Review_Engine_One_Pager.pdf) | **The one-pager.** 1 page, A4 portrait (210 × 297 mm), vector — same brand and offer, condensed for email / print. |
| [`build_deck.py`](./build_deck.py) | Generator for the deck. Single source of truth for layout + copy. |
| [`build_onepager.py`](./build_onepager.py) | Generator for the A4 one-pager. Reuses `build_deck.py`'s design system, retargeted from the 960 × 540 slide grid to A4. |
| [`fonts/`](./fonts) | Inter (Regular / SemiBold / Bold / ExtraBold), SIL OFL 1.1 — embedded in the PDF. |

## Rebuilding

```bash
pip install reportlab python-pptx
python3 sales/build_deck.py            # both files
python3 sales/build_deck.py --pdf-only # PDF only
python3 sales/build_onepager.py        # A4 one-page leave-behind
```

No LibreOffice, Chromium, or headless browser is involved: the PDF is drawn directly with
ReportLab vectors, and the `.pptx` is written with python-pptx from the same 960 × 540 pt grid,
so the two stay aligned.

## The 8 slides

1. **Title** — *Turn Every Happy Customer Into a 5-Star Google Review — Automatically*
2. **The Hidden Revenue Leak** — 70%+ / 90% / one angry customer
3. **How Our Smart Rating Funnel Works** — 15-second rating → Path A (4–5★ → Google) / Path B (1–3★ → private shield + owner alert)
4. **3 Channels Working Together** — front-desk portal · counter QR standee · 3-touch email follow-up
5. **Why Business Owners Love It** — before/after comparison table
6. **Real ROI Math** — 15–25 reviews → top 3 Maps pack → 5–15 extra walk-ins → ₹25,000–₹1,00,000+ a month
7. **Simple, Transparent Packages** — Starter ₹14,999 / $299 (one-time, was ₹24,999) · Pro ₹19,999 / $399 setup + ₹2,499/mo
8. **Experience It Live at Your Front Desk — 7-Day Free Pilot** — Day 1: 15-min custom setup → Days 2–7: test live with your customers → Day 7: keep it forever for a one-time ₹14,999 ($299)

## The one-pager (A4)

One page, top to bottom: masthead → headline → three problem stats → the 15-second funnel
(Path A / Path B) → the three channels → both packages with the struck-through anchor price →
the ROI strip → the 7-day pilot block with the Day 1 / Days 2–7 / Day 7 timeline and the
contact line.

It imports `build_deck.py` and rebinds `W`, `H`, `M`, `CW` to A4, so palette, fonts, measured-text
helpers and the vector icons are shared with the deck — the two files can never drift apart. All
copy lives in `build_onepager.py`; the vertical rhythm is tuned so the pilot block lands above the
footer rule (there is an `assert` that fails the build if it ever overflows the page).

## Design system

| Token | Value |
|---|---|
| Deep slate | `#0F172A` (background gradient to `#070C16`) |
| Warm gold | `#F59E0B` (accents, highlights, primary CTA colour) |
| Card / line | `#141F36` / `#26324B` (`.pptx` uses `#18243E` for raised cards) |
| Text | `#FFFFFF` · `#9FB0C7` muted · `#64748B` faint |
| Accents | emerald `#10B981`-adjacent gold for positive, red `#EF4444` for "before" |
| Typeface | Inter — 42 pt display, 28 pt slide titles, 9.5–11.5 pt body |
| Icons | hand-drawn vectors in `build_deck.py` (star, shield, monitor, QR, envelope, pin) |

Every string is measured before it is drawn (`tw`, `wrap`, `fit` in `build_deck.py`), so text
wraps inside its box instead of colliding with the next element.

## Presenting notes

- Slides 1–8 are ordered as a sales arc: hook → pain → mechanism → proof → offer → close.
- Slide 7 leads with **Starter** (one payment, no recurring cost); Pro is the upsell for owners
  who want zero involvement.
- Slide 8 ends on the 7-day pilot: we brand the portal, QR standee and review engine there and then,
  the owner tests it with real customers for a week, and pays the one-time ₹14,999 ($299) only after
  the team has seen it run.
- Contact block is deliberately location-free (`Vamsi · Smart Pursuit Automation · Live Demo & Custom Setup`)
  so the deck can be presented anywhere.
