# Smart-Pursuit-Automation

Automation tools for Pydimamba Reading Hall — Google Sheets + Apps Script + static pages.

## Automated Google Review & Reputation Engine

Automatically email customers 2 hours after their visit and route their rating:

- **4–5 stars** → redirected to your public Google review page
- **1–3 stars** → private feedback → logged to a sheet + owner alert (never goes to Google)

| Piece | Location |
|---|---|
| Google Sheet | [Client - Google Review Engine](https://docs.google.com/spreadsheets/d/1Kggw-52yZDzl9LeO_Nb5IuPgXL4JjHohJbWyVTc0Mlo/edit) (`1Kggw-52yZDzl9LeO_Nb5IuPgXL4JjHohJbWyVTc0Mlo`) |
| Apps Script | [`review-engine/Code.gs`](./review-engine/Code.gs) — hourly sender + `doPost` webhook |
| Rating page | [`review-engine/rate.html`](./review-engine/rate.html) — mobile-first Tailwind page |
| Setup guide | [`review-engine/README.md`](./review-engine/README.md) |

### Quick start

1. Open the [Sheet](https://docs.google.com/spreadsheets/d/1Kggw-52yZDzl9LeO_Nb5IuPgXL4JjHohJbWyVTc0Mlo/edit) → **Extensions → Apps Script** → paste `review-engine/Code.gs`.
2. Edit `CONFIG` (Google review link, `rate.html` URL, owner email) → run `createHourlyTrigger()` → deploy as Web App (*Anyone*).
3. Put the Web App URL into `rate.html` as `APPS_SCRIPT_WEBHOOK_URL`, host it (GitHub Pages), and set `CONFIG.RATE_PAGE_URL`.
4. Add customers to the `Customers` tab — the hourly script emails them 2h after `Visit_Timestamp`.

See [`review-engine/README.md`](./review-engine/README.md) for full setup, testing, and troubleshooting.

## Sales deck

[`sales/Google_Review_Engine_Pitch_Deck.pdf`](./sales/Google_Review_Engine_Pitch_Deck.pdf) — 8-slide executive pitch
(16:9, vector, print-ready) plus an editable
[`.pptx`](./sales/Google_Review_Engine_Pitch_Deck.pptx). Both are generated from
[`sales/build_deck.py`](./sales/build_deck.py); see [`sales/README.md`](./sales/README.md).
