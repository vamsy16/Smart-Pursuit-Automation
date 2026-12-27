# Automated Google Review & Reputation Engine

> **Full documentation:** [`docs/TECHNICAL_DOCUMENTATION.md`](../docs/TECHNICAL_DOCUMENTATION.md)
> (and [`TECHNICAL_DOCUMENTATION.pdf`](../docs/TECHNICAL_DOCUMENTATION.pdf)) — architecture,
> complete API reference, sheet schema, the 10-minute onboarding runbook, the trial/handover
> protocol, quotas and a troubleshooting matrix. This README is the quick start; that manual is
> the reference.

Automatically email customers **2 hours after their visit** and route their rating:

- **4–5 stars** → redirected to your public Google review page
- **1–3 stars** → private feedback form → logged to a sheet + owner alert (never goes to Google)

## Architecture

```
Customers sheet ──(hourly trigger)──▶ Code.gs ──email──▶ Customer
                                          ▲                    │
                                          │                    ▼
                              doPost(e) ◀── rate.html ◀── link in email
                                          │
                                          ├──▶ Private_Feedback sheet
                                          └──▶ Owner alert email
```

| Piece | Location |
|---|---|
| Google Sheet | [Client - Google Review Engine](https://docs.google.com/spreadsheets/d/1Kggw-52yZDzl9LeO_Nb5IuPgXL4JjHohJbWyVTc0Mlo/edit) |
| Apps Script | `Code.gs` (paste into Extensions → Apps Script) |
| Rating page | `rate.html` (host on GitHub Pages / Netlify) |

## Google Sheet

**Spreadsheet ID:** `1Kggw-52yZDzl9LeO_Nb5IuPgXL4JjHohJbWyVTc0Mlo`

### Tab 1 — `Customers`

| Customer_Name | Email | Service_Taken | Visit_Timestamp | Review_Request_Sent | Rating_Clicked | Status |
|---|---|---|---|---|---|---|
| Ananya Iyer | ananya.iyer@example.com | SEO Retainer | 2026-12-27 10:00:00 | FALSE | | Pending |
| Arjun Mehta | arjun.mehta@example.com | Landing Page Design | 2026-12-27 15:45:00 | FALSE | | Pending |

Add a row per customer after their visit. The hourly script picks up rows
where `Visit_Timestamp` is ≥ 2 hours old and `Review_Request_Sent` is FALSE.

### Tab 2 — `Private_Feedback`

| Timestamp | Customer_Name | Email | Star_Rating | Feedback_Message |
|---|---|---|---|---|

Populated automatically by `doPost(e)` for 1–3 star ratings.

## Setup (one-time, ~10 minutes)

### 1. Apps Script

1. Open the [Sheet](https://docs.google.com/spreadsheets/d/1Kggw-52yZDzl9LeO_Nb5IuPgXL4JjHohJbWyVTc0Mlo/edit) → **Extensions → Apps Script**.
2. Replace the default `Code.gs` with the contents of [`Code.gs`](./Code.gs).
3. Edit the `CONFIG` block at the top:
   - `GOOGLE_REVIEW_LINK` — your Google Business Profile review link
     (Google Business Profile → *Get more reviews* → copy link).
   - `RATE_PAGE_URL` — public URL of `rate.html` (step 3 below).
   - `OWNER_EMAIL` — where 1–3 star alerts go (leave blank to use your Gmail).
   - `BUSINESS_NAME` / `BUSINESS_TAGLINE` — shown in emails.
4. Run **`createHourlyTrigger()`** once and authorise. This creates the
   every-hour trigger for `checkAndSendReviewRequests()`.
5. **Deploy → New deployment → Web app**
   - *Execute as:* **Me**
   - *Who has access:* **Anyone**
   - Deploy and copy the **Web App URL** (`https://script.google.com/macros/s/.../exec`).
6. Verify: open the Web App URL in a browser → you should see
   `{"status":"ok", ...}`.

### 2. Wire up `rate.html`

Edit the two constants at the top of the `<script>` in [`rate.html`](./rate.html):

```js
const GOOGLE_REVIEW_LINK = 'https://g.page/r/YOUR_GOOGLE_REVIEW_LINK';
const APPS_SCRIPT_WEBHOOK_URL = 'https://script.google.com/macros/s/YOUR_WEB_APP_ID/exec';
```

### 3. Host `rate.html`

Any static host works. Easiest: **GitHub Pages**.

```bash
# from the repo root, after committing review-engine/
# GitHub → Settings → Pages → Source: Deploy from branch → main / (root)
```

Then set `CONFIG.RATE_PAGE_URL` in `Code.gs` to the live URL, e.g.
`https://vamsy16.github.io/Smart-Pursuit-Automation/review-engine/rate.html`,
and re-deploy the Web App (Deploy → Manage deployments → edit → New version).

### 4. Test end-to-end

1. In `Customers`, set a test row's `Visit_Timestamp` to **3 hours ago**,
   `Review_Request_Sent = FALSE`, `Status = Pending`.
2. In the Apps Script editor, run **`testRun()`** → check the test email inbox.
3. Click the link in the email → `rate.html` opens with the name prefilled.
4. Click **2 stars** → fill the form → submit.
5. Verify: a row appears in `Private_Feedback`, the `Customers` row shows
   `Rating_Clicked = 2` / `Status = Private Feedback Received`, and the
   owner inbox receives an alert.
6. Repeat with **5 stars** → you should be redirected to Google.

## How the hourly check works

`checkAndSendReviewRequests()` (runs every hour):

1. Reads `Customers!A2:G` in one call.
2. Skips rows with an invalid email, `Review_Request_Sent = TRUE`, or a
   `Visit_Timestamp` less than `CONFIG.DELAY_HOURS` (2) old.
3. Sends a personalised email (plain text + HTML) linking to
   `rate.html?name=…&email=…`.
4. Sets `Review_Request_Sent = TRUE` and `Status = Request Sent`.

Uses `LockService` so overlapping runs can't double-send.

## How the webhook works

`doPost(e)` accepts form-encoded or JSON posts from `rate.html`:

| Rating | Action |
|---|---|
| 1–3 ★ | Append to `Private_Feedback`, update `Customers`, email owner alert |
| 4–5 ★ | Update `Customers` (`Redirected to Google`), return Google link |

`rate.html` uses `fetch(..., { mode: 'no-cors' })` with
`application/x-www-form-urlencoded` — the standard pattern for Apps Script
Web Apps (which don't support CORS preflight).

## Troubleshooting

| Symptom | Fix |
|---|---|
| No emails sent | Check `View → Executions` in Apps Script; confirm the hourly trigger exists (`createHourlyTrigger()` ran) and `Visit_Timestamp` is ≥ 2h old. |
| `doPost` returns error | Check `View → Executions` for the stack trace; confirm the Web App is deployed as *Anyone* and you pasted the latest version. |
| Feedback not in sheet | Confirm the `Private_Feedback` tab exists with the exact header row; check `Logger.log` output. |
| Owner alert missing | Set `CONFIG.OWNER_EMAIL` explicitly, or check spam for the script owner's Gmail. |
| Rate page shows "not configured" | Replace `YOUR_WEB_APP_ID` in `rate.html` with your real Web App URL. |

## Files

- [`Code.gs`](./Code.gs) — Apps Script: hourly sender + `doPost` webhook + owner alerts
- [`rate.html`](./rate.html) — mobile-first Tailwind rating page (4–5 ★ → Google, 1–3 ★ → private form)
