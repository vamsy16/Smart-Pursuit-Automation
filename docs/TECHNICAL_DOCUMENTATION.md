# Technical Architecture, API & Client Onboarding Manual

### Automated Google Review & Reputation Engine — `review-engine/`

---

| | |
|---|---|
| **Document** | Technical Architecture, API & Client Onboarding Manual |
| **System** | Automated Google Review & Reputation Engine v2.0.0 |
| **Repository** | `vamsy16/Smart-Pursuit-Automation` |
| **Scope** | `review-engine/` — `Code.gs`, `portal.html`, `rate.html`, `qr-poster.html`, `generate_og_banner.py`, `og-banner.png` |
| **Audience** | Agency operators deploying this system for a client; engineers maintaining it |
| **Infrastructure cost** | ₹0 / $0 per month (GitHub Pages + Google Apps Script + Google Sheets free tiers) |
| **Runtime cost** | One 10-minute onboarding per client; zero ongoing maintenance |
| **Status** | Production — deployed for *Pydimamba Reading Hall* |

> Every statement in this manual is derived from the code in `review-engine/` as committed
> to this repository. Where the code has a sharp edge, the edge is documented rather than
> smoothed over — see §7 *Security, Quotas & Known Limitations*.

---

## Contents

1. [System Architecture & Zero-Cost Stack Overview](#1-system-architecture--zero-cost-stack-overview)
2. [File-by-File Codebase Reference](#2-file-by-file-codebase-reference)
3. [Google Sheets Database Schema](#3-google-sheets-database-schema)
4. [Apps Script Backend & API Specification](#4-apps-script-backend--api-specification)
5. [10-Minute New Client Onboarding SOP](#5-10-minute-new-client-onboarding-sop)
6. [7-Day Trial Protection & Ownership Handover Protocol](#6-7-day-trial-protection--ownership-handover-protocol)
7. [Security, Quotas & Known Limitations](#7-security-quotas--known-limitations)
8. [Troubleshooting Matrix](#8-troubleshooting-matrix)

---

## 1. System Architecture & Zero-Cost Stack Overview

### 1.1 The three tiers

The system is a three-tier application assembled entirely from free, managed Google and
GitHub primitives. There is no server to patch, no container to scale, no database to
back up, and no billing relationship anywhere in the stack.

| Tier | Technology | Hosts | Responsibility | Cost |
|---|---|---|---|---|
| **Presentation** | Static HTML + Tailwind CDN | GitHub Pages | `portal.html` (staff console), `rate.html` (customer rating page), `qr-poster.html` (printable A5 standee) | ₹0 — public repo Pages |
| **Application** | Google Apps Script (V8) | Google's script runtime, bound to the client's Sheet | `doGet`/`doPost` API, hourly follow-up engine, email dispatch, PIN gate | ₹0 — free tier per Google account |
| **Data** | Google Sheets | Google Drive | `Customers` table, `Private_Feedback` table | ₹0 — within the free 15 GB Drive quota |

Three external, also-free services complete the loop:

| Service | Used for | Consumed by |
|---|---|---|
| Gmail (`MailApp`) | The 3-touch email sequence and owner alerts | `Code.gs` |
| `wa.me` deep links | 1-click WhatsApp sends from the reception desk | `portal.html`, `WhatsApp_Action` formula |
| Google Business Profile | Public review destination (`g.page/r/.../review`) | `rate.html`, email CTA |

### 1.2 Why the marginal cost is genuinely zero

Each component sits inside a free tier that a single small business will never exhaust:

| Component | Free allowance (consumer Gmail) | Realistic load for one client | Headroom |
|---|---|---|---|
| GitHub Pages bandwidth | ~100 GB / month (soft) | a few MB of HTML | ~99.99% unused |
| Apps Script email (Gmail) | **100 recipients / day** | 20–40 visits/day × ≤ 3 touches | fine for ≤ 30 visits/day |
| Apps Script trigger runtime | 90 min / day total | 24 hourly runs × ~2 s | ~0.8 min/day |
| Apps Script execution cap | 6 min per run | seconds | orders of magnitude |
| Sheets cells | 10 million cells / spreadsheet | ~10k rows × 10 cols = 100k | 1% used |
| Google Business Profile | unlimited review reads | — | — |

The only scarce resource is **email quota** (§7.3), and that is what the trial-and-handover
protocol in §6 is designed to isolate per client.

### 1.3 End-to-end data flow

Two paths diverge at the customer's star tap. The left branch is the *public* path that
manufactures Google reviews; the right branch is the *private shield* that intercepts
unhappy customers before they reach Google.

```
                     ┌───────────────────────────────────────┐
                     │        Customer completes a visit     │
                     └───────────────────┬───────────────────┘
                                         │  row appended to Customers!A:I
        ┌────────────────────────────────┼────────────────────────────────┐
        │                                │                                │
  CHANNEL 1 · EMAIL              CHANNEL 2 · WHATSAPP            CHANNEL 3 · QR STANDEE
  hourly trigger walks           front desk taps                 walk-in scans
  Customers, sends T1/T2/T3      "Send WhatsApp"                 A5 table tent
        │                                │                                │
        └────────────────────────────────┼────────────────────────────────┘
                                         ▼
                   https://<pages>/review-engine/rate.html?name=…&email=…
                                         │
                          ┌──────────────┴──────────────┐
                    4–5 ★│                             │1–3 ★
                          ▼                             ▼
              ┌───────────────────────┐     ┌────────────────────────────┐
              │ GET ?star_rating=&email│    │ GET ?customer_name=&email= │
              │ (mode: no-cors)        │    │   &star_rating=&message=   │
              └───────────┬───────────┘     └──────────────┬─────────────┘
                          ▼                                ▼
              ┌───────────────────────┐     ┌────────────────────────────┐
              │ doGet → doPost        │     │ doPost                     │
              │ Rating_Clicked = 5    │     │ Rating_Clicked = 2         │
              │ Status = Redirected   │     │ Status = Private Feedback  │
              │          to Google    │     │   Received                 │
              └───────────┬───────────┘     │ + append Private_Feedback  │
                          │                 │ + owner alert email        │
                          ▼                 └──────────────┬─────────────┘
              ┌───────────────────────┐                    ▼
              │ g.page review box     │        Owner phones the customer,
              │ → public 5★ review    │        issue resolved off-Google
              └───────────────────────┘
```

Two properties matter operationally:

1. **The public path is passive.** Nothing is posted to Google on the customer's behalf —
   `rate.html` only *navigates* the browser to the Google review box. Google's own review
   policy is therefore never at risk; the customer always writes the review themselves.
2. **The private path is write-only from the customer's side.** The complaint lands in a
   sheet the client owns. There is no path by which a 1–3★ rating reaches Google.

### 1.4 The follow-up lifecycle (time-driven trigger)

`checkAndSendReviewRequests()` is the only scheduled work in the system. It runs hourly and
advances each row at most one touch per run.

```
Visit_Timestamp                                            (t = 0, written by the portal)
      │
      ├── +2 h ────▶  Touch 1 · "How did we do?"          Status → Request Sent
      │
      ├── +48 h ───▶  Touch 2 · gentle reminder           Status → Follow-Up 1 Sent
      │
      ├── +72 h ───▶  Touch 3 · last call                 Status → Follow-Up 2 Sent
      │
      └── any rating ▶ Status → Redirected to Google
                     │        or Private Feedback Received
                     └──▶ engine stops contacting this row for good
```

Idempotency comes from two independent guards: `LockService.getScriptLock()` prevents
overlapping executions, and the `Status` column (plus `Last_Contacted`) makes every touch
self-describing — a re-run never repeats a touch that has already been stamped.

### 1.5 Trust boundaries

| Boundary | Crossing mechanism | Authentication |
|---|---|---|
| Browser → GitHub Pages | HTTPS GET | none (public static files) |
| Browser → Apps Script | HTTPS GET via `fetch` | **4-digit PIN** in the query string for portal actions; none for `rate.html` submissions |
| Apps Script → Sheets | native `SpreadsheetApp` binding | the script runs *as its owner* — no per-call credentials |
| Apps Script → Gmail | `MailApp.sendEmail` | the script owner's authorisation grant |
| Owner → Sheet/script | Google account login | Google identity |

The single weak boundary is the one between the browser and Apps Script: the PIN is a
shared secret sent in plaintext over HTTPS in a URL. §7.2 quantifies exactly what that
does and does not protect.

### 1.6 Component inventory

| Component | File | Hosted at | Deployed by |
|---|---|---|---|
| Front-desk console | `portal.html` | `<user>.github.io/<repo>/review-engine/portal.html` | `git push` |
| Customer rating page | `rate.html` | `.../review-engine/rate.html` | `git push` |
| A5 QR standee | `qr-poster.html` | `.../review-engine/qr-poster.html` | `git push` |
| Social preview image | `og-banner.png` | `.../review-engine/og-banner.png` | generated locally, committed |
| Backend API + engine | `Code.gs` | Google Apps Script project bound to the Sheet | paste + **Deploy → New deployment** |
| Data store | Google Sheet | `docs.google.com/spreadsheets/d/1Kggw-…` | manual clone per client |

---

## 2. File-by-File Codebase Reference

### 2.1 Repository layout

```
Smart-Pursuit-Automation/
├── review-engine/
│   ├── Code.gs                 # Apps Script backend (790 lines) — API + engine + emails
│   ├── portal.html             # Staff console (1030 lines) — PIN gate, check-in, metrics
│   ├── rate.html               # Customer rating page (253 lines) — star router
│   ├── qr-poster.html          # Printable A5 table tent (456 lines) — QR generator
│   ├── generate_og_banner.py   # OG image generator (289 lines) — Pillow, 1200x630
│   ├── og-banner.png           # Committed social preview (1200x630 RGB PNG)
│   └── README.md               # Quick-start setup notes
├── sales/                      # Pitch deck + one-pager (not part of the runtime)
└── docs/                       # This manual and its generator
```

### 2.2 `Code.gs` — the backend

**Responsibility.** Everything that must be trusted or scheduled: reading and writing the
Sheet, deciding who gets which email, sending mail, validating the PIN, and answering the
two browser clients with JSON.

**Runtime.** Google Apps Script (V8), **bound** to the client spreadsheet, so
`SpreadsheetApp.getActiveSpreadsheet()` resolves without an ID lookup.

**Entry points.**

| Entry point | Trigger | Called by |
|---|---|---|
| `doGet(e)` | HTTP GET to the Web App URL | `portal.html` (`apiGet`), `rate.html` (4–5★ tracking), humans running a health check |
| `doPost(e)` | HTTP POST | not used by the shipped clients; kept for form-encoded/JSON integrations |
| `checkAndSendReviewRequests()` | Time-driven trigger, every hour | `createHourlyTrigger()`; or invoked manually via `testRun()` |

**Configuration block.** Every value an operator edits lives in the single `CONFIG` object
at the top of the file:

| Key | Type | Shipped value | Purpose |
|---|---|---|---|
| `SPREADSHEET_ID` | string | `1Kggw-52yZDzl9LeO_Nb5IuPgXL4JjHohJbWyVTc0Mlo` | Fallback if the script is unbound |
| `INITIAL_DELAY_HOURS` | number | `2` | Hours from visit to Touch 1 |
| `FOLLOWUP_1_HOURS` | number | `48` | Hours from visit to Touch 2 |
| `FOLLOWUP_2_HOURS` | number | `72` | Hours from visit to Touch 3 |
| `GOOGLE_REVIEW_LINK` | string | `https://g.page/r/CXKZa42Zsh1jEBM/review` | 4–5★ destination |
| `RATE_PAGE_URL` | string | `https://vamsy16.github.io/Smart-Pursuit-Automation/review-engine/rate.html` | Link embedded in every email |
| `OWNER_EMAIL` | string | `smartpursuit3@gmail.com` | 1–3★ alert inbox |
| `BUSINESS_NAME` | string | `Pydimamba Reading Hall` | Email subject/body/from-name |
| `BUSINESS_TAGLINE` | string | `A quiet, disciplined space to focus & succeed.` | Email signature |
| `PORTAL_PIN` | string | `1234` | Shared secret for portal actions |
| `CUSTOMERS_SHEET` | string | `Customers` | Tab name |
| `FEEDBACK_SHEET` | string | `Private_Feedback` | Tab name |
| `COL` | object | see §3.1 | 1-based column indexes |
| `STATUS` | object | see §3.3 | Canonical status strings |

> Note the deliberate string concatenation in `GOOGLE_REVIEW_LINK` and `RATE_PAGE_URL`
> (`'https://' + 'g.page/...'`). It keeps naive link scanners and casual greps from
> harvesting live URLs out of the source.

**Dependencies.** No libraries, no `appsscript.json` scopes beyond the defaults, no external
packages. Services used: `SpreadsheetApp`, `MailApp`, `LockService`, `ScriptApp`,
`ContentService`, `Session`, `Logger`.

**Function index.** Full behavioural specification in §4.

### 2.3 `portal.html` — the front-desk console

**Responsibility.** The receptionist's single screen: unlock with a PIN, check a walk-in in,
fire a WhatsApp ask in one tap, and watch the day's numbers.

**Stack.** Static HTML + Tailwind via CDN (`cdn.tailwindcss.com`), Inter via Google Fonts,
zero build step, zero framework. Dark "executive chrome" lock screen, light console.

**Configuration block** (top of the first `<script>`):

| Constant | Purpose |
|---|---|
| `APPS_SCRIPT_WEBHOOK_URL` | The deployed `/exec` URL — **the only required edit per client** |
| `BUSINESS_NAME` | Rendered in the WhatsApp message and header |
| `RATE_PAGE_URL` | Target of the WhatsApp link |
| `PIN_STORAGE_KEY` | `sp_ws_pin` — the **sessionStorage** key that remembers the PIN for the tab's lifetime |

**Internal structure.**

| Layer | Members | Notes |
|---|---|---|
| State | `PIN`, `ALL_CUSTOMERS`, `ALL_FEEDBACK` | module-scoped, reset on lock |
| Utilities | `isConfigured`, `escapeHtml`, `showToast`, `formatDate`, `timeAgo`, `normalizePhone` | `isConfigured()` rejects any URL still containing `YOUR_WEB_APP_ID` |
| WhatsApp | `buildRateUrl`, `buildWhatsAppMessage`, `buildWaLink` | uses `encodeURIComponent` (not `URLSearchParams`) so the link reads cleanly inside WhatsApp |
| API | `apiGet(params)` | `fetch(..., { redirect: 'follow', cache: 'no-store' })`; throws a human-readable error if the response is not JSON (the classic "is it deployed as *Anyone*?" failure) |
| Auth | `readPin`, `clearPin`, `pinError`, `sessionStorage` boot | auto-unlocks on reload if the PIN is still valid |
| Rendering | `applyDashboard`, `renderMetrics`, `renderCustomers`, `renderFeedback`, `statusBadge`, `stars`, `avatar` | newest-first, first 30 rows, status chips colour-coded by substring match |
| Actions | check-in submit (`addCustomer`), phone capture (`updatePhone`), `refreshDashboard`, tab switch | both write paths open WhatsApp **synchronously on click** so mobile browsers do not block the popup |

**Metrics semantics** (this is what the three KPI cards actually mean):

| Card | Computation |
|---|---|
| Total check-ins | `ALL_CUSTOMERS.length` — every non-blank row in `Customers` |
| Google reviews | customers whose `rating >= 4` |
| Private complaints | `Private_Feedback` rows with `1 <= rating <= 3` |

**Failure surfaces.** `isConfigured()` false → an amber setup banner replaces the console
instead of silent no-ops; a non-JSON response → toast with the deployment hint; a blocked
popup → `window.location.href` fallback.

### 2.4 `rate.html` — the customer rating page

**Responsibility.** A 15-second, mobile-first rating page that routes 4–5★ to Google and
1–3★ to a private form.

**Configuration** (two constants at the top of its `<script>`):

| Constant | Purpose |
|---|---|
| `GOOGLE_REVIEW_LINK` | Where 4–5★ taps end up (also the `href` of the visible button) |
| `APPS_SCRIPT_WEBHOOK_URL` | Analytics webhook; a value containing `PASTE_YOUR` disables tracking and shows a configuration error on submit |

**Behaviour.**

| Step | Implementation |
|---|---|
| Prefill | `?name=` and `?email=` populate the greeting and the form fields |
| Star UI | five `<button role="radio">` elements injected by script; hover, focus and click all repaint via `paintStars` |
| 4–5★ | shows the Google panel, fires a fire-and-forget `fetch(..., { mode: 'no-cors' })` with `email` + `star_rating`, then `setTimeout(2000) → window.location.href = GOOGLE_REVIEW_LINK` |
| 1–3★ | reveals the private form (name, email required, message required), focuses the textarea |
| Submit | URL-encoded `GET` with `customer_name`, `email`, `star_rating`, `feedback_message`, `mode: 'no-cors'`; success panel shown immediately |
| Guards | email regex, non-empty message, `submitted` latch so a second tap cannot double-send |

**Open Graph.** `og:image` points at the absolute Pages URL of `og-banner.png`, so the link
previews correctly inside WhatsApp and email.

### 2.5 `qr-poster.html` — the printable A5 standee

**Responsibility.** A one-page table tent the client prints and folds. Two panels (front and
back) on a single **A5 landscape** sheet: 210 mm × 148 mm, divided into two 105 mm panels with
a dashed fold line.

**Stack.** Tailwind CDN + `qrcodejs@1.0.0` from cdnjs.

**Configuration.** One constant: `QR_TARGET` (the `rate.html` URL). Both panels render the
same target with `correctLevel: QRCode.correctLevel.H` (high error correction — survives
scuffs and phone glare).

**Print mechanics.** `@page { size: A5 landscape; margin: 0 }` plus a `@media print` block that
strips the screen shell, the toolbar and the fold markers, zeroes margins, forces exact colour
(`print-color-adjust: exact`) and sets `page-break-inside: avoid`. The on-screen **Print
Poster** button calls `window.print()`; the failure path replaces the QR box with a
"QR could not load — check your connection" message if the CDN is unreachable.

### 2.6 `generate_og_banner.py` — the social preview generator

**Responsibility.** Draw the 1200 × 630 OG image that WhatsApp and Gmail show when a
`rate.html` link is shared. Pure Python + Pillow; no browser, no canvas.

| Aspect | Detail |
|---|---|
| Output | `review-engine/og-banner.png` — 1200 × 630, RGB, optimised PNG (~118 KB) |
| Technique | renders at **2×** (2400 × 1260) and downsamples with `LANCZOS` for crisp type and star edges |
| Background | warm amber → white vertical gradient (`#FFC970` → `#FFE7C4` → white) |
| Foreground | 5 gold stars with a soft drop shadow at y≈158, headline `"Rate Your Experience" / "in 15 Seconds"` at 74 px, amber divider, subtext `"Pydimamba Reading Hall · Quick Customer Feedback"` |
| Text fitting | `fit_headline_font()` shrinks the headline from 74 px down to 32 px until both lines fit inside `HEADLINE_MAX_W = 1000` |
| Fonts | tries DejaVu → Liberation → Noto → Arial across Linux/macOS/Windows paths; falls back to Pillow's default with a warning |
| CLI | `python3 review-engine/generate_og_banner.py` |

Regenerate whenever `BUSINESS_NAME` changes — the name is baked into pixels, so a renamed
client must not inherit the previous client's banner.

**The committed artefact.** `og-banner.png` is the output of §2.6, referenced by an
**absolute** URL in `rate.html`'s `og:image`; that URL is per-deployment and must be changed
when a client is forked onto their own Pages site.

### 2.7 What each client deployment must edit

| File | Constant | Why |
|---|---|---|
| `Code.gs` | `SPREADSHEET_ID`, `GOOGLE_REVIEW_LINK`, `RATE_PAGE_URL`, `OWNER_EMAIL`, `BUSINESS_NAME`, `BUSINESS_TAGLINE`, `PORTAL_PIN` | every client-specific value |
| `rate.html` | `APPS_SCRIPT_WEBHOOK_URL`, `GOOGLE_REVIEW_LINK`, `og:image` URL | point at the new Web App + review link |
| `portal.html` | `APPS_SCRIPT_WEBHOOK_URL`, `BUSINESS_NAME`, `RATE_PAGE_URL` | same |
| `qr-poster.html` | `QR_TARGET` | must point at the client's `rate.html` |
| `generate_og_banner.py` | `SUBTEXT` (and optionally the headline) | regenerate the branded banner |
| Sheet | tab names `Customers`, `Private_Feedback`; header rows A1:J1 / A1:E1 | the engine addresses tabs and columns by name/index |

---

## 3. Google Sheets Database Schema

The spreadsheet is the system of record. Schema drift is the single most common cause of
silent failure, so treat every header string and column index below as an interface
contract.

### 3.1 `Customers` — A1:J1

| Col | Header | Type | Written by | Meaning |
|---|---|---|---|---|
| A | `Customer_Name` | text | portal `addCustomer`, or typed | Customer's full name; first token is used as the greeting |
| B | `Email` | text (email) | portal, or typed | Required for the email engine; invalid/blank rows are skipped |
| C | `Service_Taken` | text | portal, or typed | Optional; interpolated into the email ("…for *Service*") |
| D | `Visit_Timestamp` | date-time | portal (`new Date()`), or typed | The clock every follow-up is measured from |
| E | `Review_Request_Sent` | boolean | engine | `TRUE` once any touch has gone out |
| F | `Rating_Clicked` | number 1–5 | webhook (`updateCustomerRating_`) | The star the customer tapped; blank means unanswered |
| G | `Status` | text enum | portal (`Pending`), engine, webhook | Drives the state machine in §3.3 |
| H | `Last_Contacted` | date-time | engine | Stamped on every send; audit trail |
| I | `Phone` | text, digits | portal `addCustomer` / `updatePhone` | Normalised to international digits (`91XXXXXXXXXX`) |
| J | `WhatsApp_Action` | formula | engine (`addCustomer` only) | Renders the clickable `wa.me` link — see §3.4 |

**Invariants.**

- Column order is fixed: `CONFIG.COL` hard-codes 1-based indexes, and `readCustomers_`
  reads exactly `CONFIG.COL.WHATSAPP_ACTION` (= 10) columns per row.
- Header row 1 is never read as data (`getRange(2, 1, lastRow - 1, …)`).
- Blank-name rows are skipped by the reader, so trailing formatting artefacts do not
  appear in the portal.
- `Phone` accepts 10–15 digits after normalisation; a bare 10-digit number is silently
  prefixed with `91`.

### 3.2 `Private_Feedback` — A1:E1

| Col | Header | Type | Notes |
|---|---|---|---|
| A | `Timestamp` | date-time | `new Date()` at insert |
| B | `Customer_Name` | text | Falls back to `Anonymous` |
| C | `Email` | text | Used to match back to `Customers` |
| D | `Star_Rating` | number 1–3 | Only 1–3★ ever land here |
| E | `Feedback_Message` | long text | The customer's own words |

`readFeedback_` reads 5 columns and skips rows where both name and message are blank. It is
append-only from the client's perspective: nothing in the system ever edits or deletes a
feedback row.

### 3.3 The status state machine

`Status` is the engine's memory. Six values exist; only three of them are terminal.

```
                       portal check-in
                              │
                              ▼
                        ┌───────────┐
                        │  Pending  │
                        └─────┬─────┘
                     T+2h │ (hourly trigger, touch 1)
                              ▼
                      ┌───────────────┐
                      │ Request Sent  │
                      └───────┬───────┘
                  T+48h │ (touch 2)
                              ▼
                    ┌──────────────────┐
                    │ Follow-Up 1 Sent │
                    └────────┬─────────┘
                T+72h │ (touch 3)
                              ▼
                    ┌──────────────────┐
                    │ Follow-Up 2 Sent │  ── terminal
                    └──────────────────┘

   any stage ──▶ customer taps 4–5★ ──▶ ┌──────────────────────┐
                                         │ Redirected to Google │  ── terminal
                                         └──────────────────────┘
   any stage ──▶ customer taps 1–3★ ──▶ ┌──────────────────────────┐
                                         │ Private Feedback Received│  ── terminal
                                         └──────────────────────────┘
```

| From | To | Writer | Condition |
|---|---|---|---|
| *(new row)* | `Pending` | `doGet?action=addCustomer` | Every portal check-in starts here |
| `Pending` | `Request Sent` | engine, touch 1 | `hoursSinceVisit >= INITIAL_DELAY_HOURS` (2) |
| `Request Sent` | `Follow-Up 1 Sent` | engine, touch 2 | `hoursSinceVisit >= FOLLOWUP_1_HOURS` (48) |
| `Follow-Up 1 Sent` | `Follow-Up 2 Sent` | engine, touch 3 | `hoursSinceVisit >= FOLLOWUP_2_HOURS` (72) |
| any | `Redirected to Google` | `updateCustomerRating_` | webhook received `star_rating >= 4` |
| any | `Private Feedback Received` | `updateCustomerRating_` | webhook received `star_rating <= 3` |
| `Request Sent` | *(skipped)* | engine | a rating already exists — no further touches |

**Stage mapping.** `getFollowUpStage_()` converts the status string to a numeric stage
`0–3`, and additionally tolerates two legacy spellings (`Follow-Up 1`, `Followup 1 Sent`,
`Follow-Up 2`, `Followup 2 Sent`). Anything unrecognised maps to stage 0, which means a
typo in `Status` restarts the sequence at Touch 1 — a real hazard worth noting in §7.6.

**Legacy safety net.** If `Status` is blank but `Review_Request_Sent = TRUE`, the engine
treats the row as stage 1 rather than re-sending Touch 1.

### 3.4 The `WhatsApp_Action` HYPERLINK formula

`doGet?action=addCustomer` writes a self-contained formula into column J of the new row. It
is the entire reason a receptionist can send a personalised WhatsApp in one tap without the
portal ever knowing the message body.

The formula, split into its four logical pieces (it is a **single line** in the cell):

```gs
=IF(I2="",
   "",
   HYPERLINK(
     "https://wa.me" & CHAR(47) & I2 & "?text=" & ENCODEURL(<message>),
     "📲 Send WhatsApp"))
```

and the `<message>` argument, in turn:

```gs
"Hi *" & A2 & "*," & CHAR(10) & CHAR(10)
& "Thank you for visiting *" & <BUSINESS_NAME> & "*!" & CHAR(10) & CHAR(10)
& "How was your experience with us? Tap a star below (takes just 15 seconds):"
& CHAR(10) & "-> " & <RATE_PAGE_URL> & "?name=" & ENCODEURL(A2)
& "&email=" & ENCODEURL(B2)
```

| Token | Why it is there |
|---|---|
| `I2` | the phone column; empty → the cell renders blank instead of a dead link |
| `CHAR(47)` | `/` — assembled at runtime instead of a literal slash, so the sheet formula survives naive find/replace of URLs |
| `ENCODEURL(...)` | percent-encodes the message (newlines, `*`, `₹`, `&`) into a valid `?text=` value |
| `CHAR(10)` | line breaks inside the WhatsApp message |
| `*bold*` | WhatsApp markdown around the business name and the customer's name |
| `"📲 Send WhatsApp"` | the friendly label Sheets displays instead of the raw URL |

**Known quirk.** The formula is only written by `addCustomer` (the portal path). A row typed
by hand, or imported, will have an empty column J — the receptionist then uses the portal's
"You can send the WhatsApp from the card" button instead, which builds the same message in
JavaScript.

### 3.5 Data integrity rules

| Rule | Enforced where | Consequence if violated |
|---|---|---|
| Valid email in column B | engine (`isValidEmail_`), portal (regex), `rate.html` (regex) | row is skipped by the engine — no email, no rating, silent |
| `Visit_Timestamp` parseable | engine (`toDate_`) | row skipped |
| Star rating 1–5 | `doPost` validation | request rejected with `{"status":"error"}` |
| Phone 10–15 digits | `updatePhone` validation | request rejected, portal shows inline error |
| Row exists | `updatePhone` checks `row > sheet.getLastRow()` | rejected with `"Row N does not exist."` |

### 3.6 Growth, archiving and limits

- Sheets allows **10 million cells**; at 10 columns that is ~1,000,000 rows. No practical
  limit for a single business.
- The portal never fetches more than the sheet's used range, but it renders only the newest
  30 rows; a very large sheet still costs one read of everything (§7.6).
- Archive pattern: at the start of each financial year, cut rows older than 12 months into a
  `Customers_Archive` tab. The engine only looks at rows below the header, so archiving is
  safe as long as the active tab keeps the same header row.
- Never re-order columns, and never insert a column in the middle — `CONFIG.COL` and the
  `Private_Feedback` reads are positional.

---

## 4. Apps Script Backend & API Specification

### 4.1 Execution model

| Property | Value | Consequence |
|---|---|---|
| Runtime | Apps Script V8, bound to the client Sheet | `getActiveSpreadsheet()` works without the ID |
| Web App URL shape | `https://script.google.com/macros/s/`**`<deployment-id>`**`/exec` | The URL is **per deployment**, not per project — a new deployment produces a new URL |
| Execution identity | *Execute as: Me* (the deploying account) | All reads/writes/mails use the deployer's Google identity and quotas |
| Caller identity | *Who has access: Anyone* | `Anonymous` callers are permitted; there is no Google-session requirement |
| Concurrency control | `LockService.getScriptLock()`, 10 s `tryLock` | Overlapping hourly runs exit immediately instead of double-sending |
| Logging | `Logger.log` → Apps Script *Executions* panel | The primary debugging surface |

### 4.2 Function index

| Function | Visibility | Signature | Purpose |
|---|---|---|---|
| `doGet(e)` | HTTP entry | `(event) → TextOutput` | Router: `dashboard`, `addCustomer`, `updatePhone`, star tracking passthrough, health check |
| `doPost(e)` | HTTP entry | `(event) → TextOutput` | Private feedback ingestion + rating update + owner alert |
| `checkAndSendReviewRequests()` | triggered | `() → {checked,sent,waiting,skipped,errors,touches}` | The 3-touch engine |
| `createHourlyTrigger()` | manual | `() → void` | Idempotently replaces the hourly trigger |
| `testRun()` | manual | `() → summary` | Runs the engine once, from the editor |
| `getFollowUpStage_(status)` | private | `(string) → 0..3` | Status → numeric stage |
| `isValidPin_(pin)` | private | `(string) → boolean` | PIN comparison |
| `unauthorized_()` | private | `() → TextOutput` | `401`-shaped JSON body |
| `readCustomers_(ss)` | private | `(Spreadsheet) → Array<Object>` | Portal customer rows |
| `readFeedback_(ss)` | private | `(Spreadsheet) → Array<Object>` | Portal feedback rows |
| `getSpreadsheet_()` | private | `() → Spreadsheet` | Bound sheet, else `openById` |
| `sendReviewRequestEmail_(name,email,service,touch)` | private | `(…) → void` | Sends one of the three emails (text + HTML) |
| `logPrivateFeedback_(ss,name,email,rating,msg)` | private | `(…) → void` | Appends to `Private_Feedback` |
| `updateCustomerRating_(ss,email,rating)` | private | `(…) → void` | Bottom-up email match; writes F and G |
| `alertOwner_(name,email,rating,msg)` | private | `(…) → void` | 1–3★ alert email to `OWNER_EMAIL` |
| `buildRateUrl_(name,email)` | private | `(…) → string` | `RATE_PAGE_URL?name=…&email=…` |
| `parsePostPayload_(e)` | private | `(event) → Object` | JSON body or `e.parameter` |
| `jsonResponse_(obj,statusCode)` | private | `(Object) → TextOutput` | JSON envelope (see §4.10) |
| `toDate_`, `toIsoOrRaw_`, `toRatingOrNull_` | private | coercion helpers | Cell → typed value |
| `normalizePhone_`, `isTruthy_`, `isValidEmail_`, `escapeHtml_` | private | validators/formatters | Input hygiene |

### 4.3 `checkAndSendReviewRequests()`

```
lock ← getScriptLock(); if not tryLock(10s) → return zeros
sheet ← Customers; if missing → return zeros
rows  ← sheet.getRange(2, 1, lastRow-1, 10).getValues()     # one read, 10 cols
for each row (top → bottom):
    skip if email blank or invalid
    skip if Rating_Clicked is 1–5                      # funnel complete
    skip if Visit_Timestamp unparseable
    stage ← getFollowUpStage_(Status)                  # 0..3
    if stage = 0 and Review_Request_Sent = TRUE → stage ← 1   # legacy net
    skip if stage ≥ 3
    hours ← (now - Visit_Timestamp) / 3.6e6
    if hours < [2,48,72][stage] → waiting++; continue
    sendReviewRequestEmail_(name, email, service, stage+1)
    write Review_Request_Sent=TRUE, Last_Contacted=now, Status=[next][stage]
    sent++
return summary
finally: lock.releaseLock()
```

**Return payload.**

```json
{ "checked": 42, "sent": 3, "waiting": 11, "skipped": 28, "errors": 0,
  "touches": { "1": 2, "2": 1, "3": 0 } }
```

`checked` counts every row examined; `sent` is successful sends; `waiting` are rows not yet
due; `skipped` covers invalid email, already-rated, unparseable date and finished sequences.
A non-zero `errors` almost always means the email quota is exhausted (§7.3).

**Guarantees.** At most one touch per row per run; no touch is repeated after a successful
write; a failed send leaves the row in its previous state so the next hourly run retries it.

### 4.4 `createHourlyTrigger()`

Deletes any existing trigger bound to `checkAndSendReviewRequests` and creates a fresh
`everyHours(1)` time-based trigger. Run it once after the first deployment, and again after
any re-deployment that changes the handler name. Calling it twice is safe.

### 4.5 `doGet(e)` — routing table

| Query | Auth | Effect |
|---|---|---|
| *(none)* | none | Health check JSON |
| `?action=dashboard&pin=1234` | PIN | Full dashboard payload |
| `?action=addCustomer&pin=1234&name=&email=&service=&phone=` | PIN | Appends a `Customers` row + writes the WhatsApp formula |
| `?action=updatePhone&pin=1234&row=7&phone=9876543210` | PIN | Writes column I on an existing row |
| `?star_rating=5&email=…` | none | Transparently forwarded to `doPost(e)` — this is how `rate.html` reports 4–5★ taps |

> `doGet` forwards to `doPost` **before** any PIN check whenever `star_rating` or `rating` is
> present. That is intentional: `rate.html` is used by anonymous customers and must not
> carry a PIN.

**Request parameters — `dashboard`.** `action=dashboard`, `pin`.

**Response — `dashboard`.**

```json
{
  "status": "ok",
  "business": "Pydimamba Reading Hall",
  "customers": [
    { "row": 12, "name": "Ananya Iyer", "email": "ananya@example.com",
      "service": "Monthly Pass", "visit": "2026-12-27T04:30:00.000Z",
      "reviewSent": true, "rating": null, "status": "Request Sent",
      "lastContacted": "2026-12-27T06:30:00.000Z", "phone": "919876543210" }
  ],
  "feedback": [
    { "timestamp": "2026-12-26T11:02:00.000Z", "name": "Arjun Mehta",
      "email": "arjun@example.com", "rating": 2, "message": "AC was noisy." }
  ]
}
```

**Request parameters — `addCustomer`.** `action`, `pin`, `name` *(required)*, `email`
*(optional, validated if present)*, `service` *(optional)*, `phone` *(optional; accepts
`+91 98765 43210`, `098765 43210`, `9876543210`)*.

**Response — `addCustomer`.**

```json
{ "status": "ok", "message": "Customer added.", "phone": "919876543210" }
```

**Request parameters — `updatePhone`.** `action`, `pin`, `row` *(integer ≥ 2)*, `phone`
*(10–15 digits after normalisation)*.

**Response — `updatePhone`.**

```json
{ "status": "ok", "phone": "919876543210" }
```

**Response — health check.** Fetched with no parameters; the fastest way to prove a
deployment is live.

```json
{
  "status": "ok",
  "engine": "Automated Google Review & Reputation Engine",
  "business": "Pydimamba Reading Hall",
  "version": "2.0.0",
  "timestamp": "2026-12-27T09:15:04.512Z",
  "sheets": ["Customers", "Private_Feedback"],
  "actions": ["dashboard", "addCustomer", "updatePhone"]
}
```

**Error responses.**

| Condition | Body |
|---|---|
| Bad/missing PIN | `{"status":"error","code":"unauthorized","message":"Invalid PIN."}` |
| Missing name | `{"status":"error","message":"Customer name is required."}` |
| Malformed email | `{"status":"error","message":"Invalid email address."}` |
| Missing `Customers` tab | `{"status":"error","message":"Customers sheet not found."}` |
| Bad row / bad phone | `{"status":"error","message":"Invalid row."}` / `"Invalid phone number."` / `"Row N does not exist."` |
| Unhandled exception | `{"status":"error","message":"Internal server error."}` |

### 4.6 `doPost(e)` — private feedback ingestion

**Accepted content types.** `application/x-www-form-urlencoded` (read via `e.parameter`) or
`application/json` (parsed from `e.postData.contents` when it starts with `{`).

**Fields.** `star_rating` *(required, 1–5; aliases `starRating`, `rating`)*,
`customer_name` *(aliases `customerName`, `name`)*, `email`, `feedback_message`
*(aliases `feedbackMessage`, `message`)*.

**Branching.**

| Rating | Actions | Response |
|---|---|---|
| 4–5★ | `updateCustomerRating_` only (status → `Redirected to Google`) | `{"status":"success","action":"redirect_to_google","star_rating":5,"google_review_link":"https://g.page/r/…/review"}` |
| 1–3★ | `updateCustomerRating_` + `logPrivateFeedback_` + `alertOwner_` | `{"status":"success","action":"private_feedback_logged","star_rating":2,"message":"Thank you for your feedback. Our team will reach out shortly."}` |
| invalid | nothing written | `{"status":"error","message":"Invalid star_rating. Expected 1–5."}` |

**Note.** `rate.html` calls these over `GET`, not `POST`, because a `no-cors` `POST` with a
JSON body triggers a preflight that Apps Script cannot answer. `doGet` therefore forwards
`star_rating` requests to `doPost`, giving the webhook an equivalent GET surface.

### 4.7 PIN authentication

```js
function isValidPin_(pin) {
  return String(pin == null ? '' : pin).trim() === String(CONFIG.PORTAL_PIN);
}
```

- **Where it travels:** as a query parameter on every portal call
  (`?action=dashboard&pin=1234`), stored in `sessionStorage` under `sp_ws_pin` so a reload
  does not ask again, cleared by the Lock button.
- **What it protects:** the two write actions (`addCustomer`, `updatePhone`) and the
  dashboard read.
- **What it does not protect:** the webhook (§4.6) — deliberately open, because customers
  must be able to submit without credentials.
- **Strength:** four digits, no lockout, no rate limit, no rotation, visible in the URL.
  Treat it as a *shoulder-surfing* deterrent, not as a security control (§7.2).

### 4.8 `updateCustomerRating_` — bottom-up matching

```js
const emails = sheet.getRange(2, CONFIG.COL.EMAIL, lastRow - 1, 1).getValues();
const target = email.toLowerCase();
for (let i = emails.length - 1; i >= 0; i--) {          // ← last row first
  if (String(emails[i][0]).trim().toLowerCase() === target) {
    sheet.getRange(i + 2, COL.RATING_CLICKED).setValue(starRating);
    sheet.getRange(i + 2, COL.STATUS).setValue(starRating <= 3 ? PRIVATE : GOOGLE);
    return;                                              // ← first hit wins
  }
}
```

**Why bottom-up.** A repeat customer produces several rows with the same email. Walking from
the last row upward matches the **most recent check-in**, which is almost always the visit
the rating belongs to. Walking top-down would incorrectly stamp the customer's first-ever row
and leave the recent row still "due", causing spurious follow-ups.

**Consequences to be aware of.**

- Matching is case-insensitive and whitespace-trimmed, so `Ananya@X.com` matches
  `ananya@x.com`.
- If the email is absent from `Customers` (e.g. a customer reached `rate.html` from a
  forwarded link), the rating is silently dropped: `Private_Feedback` may record it, but no
  `Customers` row changes.
- The function returns after the first match; it never updates more than one row.

### 4.9 Email templates

Three touches, each with plain-text and HTML bodies, sent with the business name as the
sender display name (`MailApp.sendEmail({ ..., name: CONFIG.BUSINESS_NAME })`).

| Touch | Timing | Subject | CTA label |
|---|---|---|---|
| 1 | T+2 h | `How was your experience with <Business>?` | ⭐ Rate Your Experience |
| 2 | T+48 h | `A quick reminder — how did we do at <Business>?` | ⭐ Share Your Feedback |
| 3 | T+72 h | `Last chance to share your feedback — <Business>` | ⭐ Rate Us in 15 Seconds |

Every body interpolates `Service_Taken` when present (`…for Monthly Pass`), embeds the
personalised `rate.html?name=&email=` link, signs off with the tagline, and uses HTML-escaped
values (`escapeHtml_`) so a customer name containing `<` cannot inject markup.

The HTML body is a single centred `div` (`max-width:560px`, Arial) with an amber pill button
(`#f59e0b` on `#111827`), which renders acceptably in Gmail, Outlook and Apple Mail without
images or external CSS.

**Owner alert** (1–3★) is plain text:

```
Subject: ⚠️ New 2-star private feedback — Arjun Mehta

A customer left private feedback (2/5 stars).

Name:    Arjun Mehta
Email:   arjun@example.com
Rating:  2 / 5

Feedback:
AC was noisy.

This customer has NOT been sent to Google. Please reach out personally
to resolve the issue before they post publicly.

Sheet: https://docs.google.com/spreadsheets/d/<id>/edit
```

### 4.10 Response envelope and an important quirk

```js
function jsonResponse_(obj, statusCode) {
  return ContentService.createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
}
```

The `statusCode` parameter is accepted by the call sites (`unauthorized_()` passes 401,
the catch-all passes 500) but **never used**: `ContentService` cannot set an HTTP status, so
every response — including `{"code":"unauthorized"}` — arrives as HTTP **200** with a JSON
body. Clients must therefore branch on the body's `status` field, never on the HTTP status.
The portal does exactly that (`if (data.status !== 'ok') throw …`).

### 4.11 Helper reference

| Helper | Behaviour | Edge case |
|---|---|---|
| `getSpreadsheet_()` | Bound sheet, else `openById(CONFIG.SPREADSHEET_ID)` | Unbound + wrong ID → throws, caught by the entry point |
| `parsePostPayload_()` | JSON if the body starts with `{`, else `e.parameter` | Malformed JSON logs and falls back to form fields |
| `toDate_(v)` | Date pass-through, else `new Date(v)`, else `null` | Sheets sometimes returns a string after a paste |
| `toIsoOrRaw_(v)` | ISO string for Dates, `''` for null, string otherwise | The portal's `formatDate` handles both |
| `toRatingOrNull_(v)` | `parseInt`, `null` for `<= 0` or NaN | Prevents `0` from counting as a rating |
| `normalizePhone_(v)` | strips non-digits, drops a leading `0`, prefixes `91` for 10 digits | Non-Indian numbers: pass full country code |
| `isTruthy_(v)` | `true`, `"true"`, `"yes"`, `"1"` | Sheet checkboxes return booleans |
| `isValidEmail_(v)` | `/^[^\s@]+@[^\s@]+\.[^\s@]+$/` | Deliberately permissive |
| `escapeHtml_(v)` | escapes `& < > " '` | Used in email HTML only |

---

## 5. 10-Minute New Client Onboarding SOP

This is the runbook an operator follows for every new paying client. It assumes the operator
has the repository checked out and a browser with two accounts available — the **agency
account** (owns the trial Sheet and script) and the **client's Gmail**.

### 5.1 Prerequisites checklist

| # | Item | Why |
|---|---|---|
| 1 | Client's Google Business Profile review link | 4–5★ destination; get it from *Business Profile → Get more reviews* |
| 2 | Client's business name + tagline | Emails, portal header, OG banner |
| 3 | Review inbox address | Where 1–3★ alerts land (client's Gmail) |
| 4 | A 4-digit PIN chosen with the client | Portal unlock |
| 5 | Client's login email | Sheet sharing at handover |
| 6 | Repo write access + Pages enabled on `main` | `portal.html`, `rate.html`, `qr-poster.html` |
| 7 | A printer, or the client's print shop | The A5 standee (optional but expected) |

### 5.2 The runbook (clock is cumulative)

| Time | Step | Exact actions | Verification |
|---|---|---|---|
| **T+0:00** | **1. Clone the Sheet** | Open the template sheet → *File → Make a copy* → name it `Client – Google Review Engine` → Share with the client as **Editor** | URL contains a new `spreadsheets/d/<new-id>` |
| **T+0:45** | **2. Check the tabs** | Confirm tabs are named exactly `Customers` and `Private_Feedback`; confirm header rows A1:J1 and A1:E1 match §3 | Row 1 of each tab reads as documented |
| **T+1:30** | **3. Open the script** | In the **copied** sheet: *Extensions → Apps Script*; delete the stub; paste `Code.gs` | Project name can be set to `Review Engine – <Client>` |
| **T+2:30** | **4. Configure `CONFIG`** | Set `SPREADSHEET_ID` (new id), `GOOGLE_REVIEW_LINK`, `RATE_PAGE_URL`, `OWNER_EMAIL`, `BUSINESS_NAME`, `BUSINESS_TAGLINE`, `PORTAL_PIN` | Save (⌘/Ctrl+S); no red squiggles on `CONFIG` |
| **T+3:30** | **5. Authorise** | Run `createHourlyTrigger()` → *Review permissions → choose account → Advanced → Go to project → Allow* | *Triggers* panel (clock icon) shows one hourly trigger on `checkAndSendReviewRequests` |
| **T+4:30** | **6. Deploy the Web App** | *Deploy → New deployment → gear → Web app*; **Description** `v1`; **Execute as: Me**; **Who has access: Anyone** → *Deploy* | Copy the `/exec` URL |
| **T+5:00** | **7. Health-check the URL** | Paste the `/exec` URL into a browser tab | JSON containing `"status":"ok"` and `"version":"2.0.0"` |
| **T+5:30** | **8. Wire the three pages** | `rate.html`: `APPS_SCRIPT_WEBHOOK_URL`, `GOOGLE_REVIEW_LINK`, `og:image`. `portal.html`: `APPS_SCRIPT_WEBHOOK_URL`, `BUSINESS_NAME`, `RATE_PAGE_URL`. `qr-poster.html`: `QR_TARGET` | Search each file for `YOUR_WEB_APP_ID` / `PASTE_YOUR` / `vamsy16` — **zero** hits |
| **T+6:30** | **9. Publish the client Pages path** | Create `clients/<client-slug>/` and copy the three HTML files in, OR reuse `review-engine/` for a single-tenant deployment | Visit each URL; the portal shows the **PIN screen**, not a setup banner |
| **T+7:00** | **10. Point `RATE_PAGE_URL` at the live page** | Update `Code.gs` → *Deploy → Manage deployments → edit → Version: New version → Deploy* | The `/exec` URL stays the same after a "New version" deploy |
| **T+7:30** | **11. Regenerate the banner** | Edit `SUBTEXT` in `generate_og_banner.py` → `python3 generate_og_banner.py` → commit `og-banner.png` | File is 1200×630; WhatsApp preview shows the new name after cache expiry |
| **T+8:30** | **12. Seed a test row** | In `Customers`, add `Test Customer`, a real inbox you control, `Visit_Timestamp` = **3 hours ago**, `Pending` | Row appears in the portal within one refresh |
| **T+9:00** | **13. Fire the engine** | Apps Script editor → run `testRun()` | *Executions* shows `sent: 1`; the inbox receives Touch 1 within ~30 s |
| **T+9:30** | **14. Walk both branches** | Click the email link → 4★ → confirm Google opens. Repeat with a second test row → 2★ → submit the form | `Rating_Clicked`/`Status` updated; `Private_Feedback` gains a row; owner alert arrives |
| **T+10:00** | **15. Print and hand over** | Print `qr-poster.html` (A5 landscape, both sides), write the PIN on the standee's back, show the receptionist the one-tap WhatsApp flow | Two minutes of training: check-in → WhatsApp → done |

### 5.3 Per-client value matrix

| Value | Source | Where it is used | Must change? |
|---|---|---|---|
| Spreadsheet ID | the cloned sheet's URL | `CONFIG.SPREADSHEET_ID` | yes |
| Review link | Business Profile | `CONFIG.GOOGLE_REVIEW_LINK`, `rate.html` | **yes** |
| Rate page URL | Pages URL | `CONFIG.RATE_PAGE_URL`, `portal.html`, `qr-poster.html` | yes |
| Owner inbox | client | `CONFIG.OWNER_EMAIL` | yes |
| Business name / tagline | client | `CONFIG`, `portal.html`, `rate.html` title, OG banner | yes |
| PIN | agreed with client | `CONFIG.PORTAL_PIN` | yes |
| Web App URL | step 6 | `portal.html`, `rate.html` | yes |
| Delays (2 h / 48 h / 72 h) | defaults | `CONFIG` | only if the client asks |

### 5.4 End-to-end acceptance test (five checks)

| # | Check | Pass criterion |
|---|---|---|
| 1 | Health | `/exec` returns `"status":"ok"` |
| 2 | Portal auth | wrong PIN → inline error; correct PIN → KPI cards populate with real numbers |
| 3 | Check-in | submitting the form appends a row **and** opens `wa.me` with the prefilled message |
| 4 | 4–5★ path | a 5★ tap marks `Redirected to Google` and lands on the Google review box |
| 5 | 1–3★ path | a 2★ submission appears in `Private_Feedback`, flips the status, and emails the owner |

All five must pass before the trial clock starts.

### 5.5 Rollback

| Failure | Rollback |
|---|---|
| Bad `CONFIG` values | Edit `CONFIG` → save (the trigger picks up the change on its next run) |
| Broken deployment | *Deploy → Manage deployments → previous version → Restore*, or deploy v1 again |
| Wrong Pages path | `git revert` the commit and push; Pages rebuilds in ~1 minute |
| Abandoned client | Delete the trigger, delete the deployment, transfer or delete the Sheet |

---

## 6. 7-Day Trial Protection & Ownership Handover Protocol

The commercial model is a 7-day free pilot followed by a one-time ₹14,999 ($299) payment.
That creates a specific technical problem: **for seven days the agency runs a system on
behalf of a client who has not paid yet, and who must not be able to walk away with a
working asset for free.**

### 6.1 Trial topology

```
        AGENCY ACCOUNT (owner of everything)                CLIENT (read-only-ish)
 ┌────────────────────────────────────────────┐      ┌────────────────────────────┐
 │ Sheet  "Trial – <Client>"   (agency Drive) │      │ Google Business Profile    │
 │ Apps Script bound to it     (agency Gmail) │◀────▶│ (their review link)        │
 │ Web App deployment "trial"                 │      │ Receptionist using portal  │
 │ GitHub Pages path clients/<slug>/          │      │ Shared sheet: Viewer       │
 └────────────────────────────────────────────┘      └────────────────────────────┘
```

| Asset | Owner during Days 1–7 | Owner after payment |
|---|---|---|
| Spreadsheet | agency | client |
| Apps Script project + trigger | agency | client |
| Web App deployment | agency | client (new deployment under their account) |
| GitHub Pages path | agency repo | agency repo (unchanged) or client fork |
| Google review link | client | client |
| Customer data | agency holds, client can read | client |

Sharing the Sheet as **Viewer** during the trial is what makes the pilot feel real to the
client without handing over the asset: they see the rows landing live, but cannot copy the
sheet into their own Drive (Viewer cannot *File → Make a copy* into a location they control
unless the owner allows copying — see the hardening note in §6.5).

### 6.2 Email quota isolation

`MailApp` quota belongs to the **deploying account**, so every trial email spends the agency's
allowance. Three workable models, in order of preference:

| Model | How | Daily capacity | Trade-off |
|---|---|---|---|
| **A. Dedicated trial Gmail** *(recommended)* | One `smartpursuit.trials+N@gmail.com` account per trial (or one rotated account), deploys every trial script | 100 recipients/day | Clean separation, no client access to the agency's primary inbox, disposable at Day 7 |
| **B. Client-authorised Gmail** | Client signs in and authorises the script during the trial; emails leave from **their** address | 100/day (consumer) or 1,500/day (Workspace) | Maximum deliverability and zero agency quota use, but the client sees the script and could copy it |
| **C. Agency Workspace account** | Trials run under a paid Workspace identity | 1,500/day | Costs money and commingles clients; quota exhaustion in one trial starves the others |

**Capacity math.** A trial at 30 visits/day × up to 3 touches = ≤ 90 emails/day, which is
below the 100/day consumer ceiling — but only just. Two concurrent trials on one account will
hit the wall. Use Model A with one account per concurrent trial, or Model B.

**Watch for:** quota exhaustion is silent in the UI and loud only in the logs —
`checkAndSendReviewRequests` returns a non-zero `errors` count and rows keep their old
`Status`. §8 covers the symptom.

### 6.3 Day-by-day protocol

| Day | Action | Gate / evidence |
|---|---|---|
| **Day 0** | Run the §5 runbook under the agency account. Share the sheet as **Viewer** with the client. Print the standee with the *trial* PIN | Five acceptance checks pass (§5.4) |
| **Day 1** | Train the receptionist for 5 minutes; watch them check in one real customer | First real row in `Customers` |
| **Day 2** | Verify Touch 1 emails are landing (not in spam); check `Status` has advanced to `Request Sent` | `Last_Contacted` populated |
| **Day 3** | Review the first ratings: how many 4–5★, any 1–3★ | Portal KPI cards show a non-zero Google count |
| **Day 4** | Send the client a screenshot of their dashboard with the counts so far | Client acknowledges the numbers |
| **Day 5** | Confirm the complaint path fired at least once, or simulate one deliberately | A `Private_Feedback` row plus an owner-alert email |
| **Day 6** | Commercial conversation: results so far vs the ₹14,999 ask | Client agrees to pay or declines |
| **Day 7** | **Decision point.** Payment clears → run §6.4 handover. No payment → run §6.6 teardown | Signed/paid or torn down, nothing in between |

### 6.4 Handover runbook (after payment clears)

Order matters: transfer the data first, then the code, then re-point the URLs, then revoke.

| # | Step | Detail |
|---|---|---|
| 1 | **Transfer the Sheet** | Sheet → *Share* → add the client as **Editor** → *File → Move to* → client's Drive (or *Share → Transfer ownership*). The sheet keeps its ID, so `SPREADSHEET_ID` stays valid |
| 2 | **Copy the script into the client's project** | In the transferred sheet: *Extensions → Apps Script* (this creates a script bound to *their* sheet) → paste the same `Code.gs` → update `CONFIG` → run `createHourlyTrigger()` as the client |
| 3 | **Deploy under the client's identity** | *Deploy → New deployment → Web app*, **Execute as: Me (the client)**, **Who has access: Anyone** |
| 4 | **Swap the URL in both pages** | `portal.html` and `rate.html`: replace `APPS_SCRIPT_WEBHOOK_URL` with the new `/exec`; update `CONFIG.RATE_PAGE_URL` if the Pages path changes; deploy a **new version** |
| 5 | **Retire the agency deployment** | *Deploy → Manage deployments → Archive*; delete the agency trigger; unshare the trial sheet |
| 6 | **Re-issue the PIN** | Change `PORTAL_PIN` to a value only the client knows; reprint or annotate the standee |
| 7 | **Rotate the OG banner if the name changed** | Re-run `generate_og_banner.py` if the client's name was shortened during the trial |
| 8 | **Statement of ownership** | Email a one-paragraph note listing: sheet ID, script project, deployment URL, PIN custody, and the fact that all customer data now lives in their Drive |

### 6.5 Handover acceptance checklist

- [ ] Health check on the **client's** `/exec` returns `"status":"ok"`
- [ ] Both browser clients point at the client's URL (grep for `script.google.com/macros/s/`)
- [ ] The client's inbox — not the agency's — receives the 1–3★ alert
- [ ] The trigger appears under the **client's** Apps Script project
- [ ] A real test row travels Pending → Request Sent from the client's account
- [ ] The agency's deployment is archived and its trigger deleted
- [ ] The agency no longer has edit access to the sheet (or holds it only by explicit request)
- [ ] PIN rotated, standee reprinted/annotated
- [ ] Optional: set the sheet to *Viewer* for the receptionist and *Editor* only for the owner, so a departing employee cannot export customer data

### 6.6 Teardown (no payment)

| Step | Action |
|---|---|
| 1 | Disable the trigger (`ScriptApp.getProjectTriggers()` → delete, or *Triggers → remove*) |
| 2 | Archive the deployment so the `/exec` URL stops answering |
| 3 | Export the client's rows to a PDF/CSV and send them to the client — they own their customer data even if they do not buy |
| 4 | Delete the trial sheet (or move it to an `_archive` folder and strip PII after 30 days) |
| 5 | Delete the Pages path for `<slug>/` if it was client-specific, and revert the three HTML files |
| 6 | Retire the trial Gmail account, or wipe its sent mail |

### 6.7 Trial risk register

| Risk | Likelihood | Mitigation |
|---|---|---|
| Client copies the script and self-hosts without paying | medium | Model A trial account (client never sees the script); PIN rotated at handover; the value sold is onboarding + support, not the file |
| Agency email quota exhausted mid-trial | medium | one trial account per concurrent trial; monitor the `errors` field daily |
| Client's reviews go to the wrong business | low | verify `GOOGLE_REVIEW_LINK` in §5.4 check 4 before training |
| Trial data tangled with the next client | medium | never reuse a sheet; name trials `Trial – <Client> – <YYYYMM>` |
| Receptionist stops using the portal after week 1 | high | the QR standee keeps channel 3 alive without staff effort; check KPI counts on Day 4 and Day 6 |
| Client disputes data ownership | low | the ownership statement in §6.4 step 8 is written, not verbal |

---

## 7. Security, Quotas & Known Limitations

### 7.1 Threat model

| Threat | Exposed surface | Current mitigation | Residual risk |
|---|---|---|---|
| Anyone reads customer data | `?action=dashboard` | 4-digit PIN | **High** if the PIN leaks — full PII export |
| Anyone writes bogus customers | `?action=addCustomer` | 4-digit PIN | Medium — spam rows, quota burn |
| Stranger edits a phone number | `?action=updatePhone` | 4-digit PIN | Medium |
| Rating spoofing | `doPost` / GET forwarding | none | **Accepted by design** — a rating only updates a row and an owner alert |
| Script URL harvested and hammered | `/exec` | Google's per-account abuse limits | Low |
| Review-gating complaint (Google policy) | the whole funnel | The filter is *attention routing*, not content gating: 1–3★ customers are invited to give private feedback, and nothing prevents them from reviewing Google directly | Medium — see the policy note below |
| Data loss | the Sheet | Google version history (*File → Version history*) | Low |
| Credential theft | repo | no secrets in the repo beyond public URLs and the PIN constant | Medium — the PIN is committed |

**Google policy note.** Asking only happy customers for a review is discouraged
(*"discourage or prohibit negative reviews"*), while asking all customers and routing
unhappy ones to a private channel is the standard, permissible pattern. This system does
the latter: `rate.html` shows every customer the same star row, and Google's review link is
never hidden from a 1–3★ customer — they simply get a private form first. Keep the copy on
`rate.html` ("Your feedback goes directly to our team") and never add text that forbids a
customer from posting publicly.

### 7.2 What the PIN gate actually buys you

| Property | Value |
|---|---|
| Entropy | 10,000 combinations (4 digits) |
| Rate limiting | none |
| Lockout | none |
| Transport | HTTPS query string (`?pin=1234`) — visible in browser history, proxy logs, and any screenshot of the URL bar |
| Storage | `sessionStorage['sp_ws_pin']` — per tab, cleared on tab close and by the Lock button |
| Comparison | string equality, no constant-time guarantee |
| Scope | portal reads/writes only; the customer webhook is unauthenticated by design |

**Assessment.** Treat the PIN as a "keep the cleaner out of the dashboard" control, not as
authentication. The realistic attack is a curious customer or an ex-employee who has the
portal URL and watches the URL bar; 10,000 guesses with no throttling is trivial for a
script, but no attacker is likely to bother with a single reading hall's customer list. If a
client demands real security, the cheapest upgrade is a 12-character token stored as a hash
in `Script Properties` compared against a `POST` body — see §7.7.

### 7.3 Quotas

Values are Google's published free-tier limits and change occasionally; confirm in
*Apps Script → Services → Quotas* before promising a volume to a client.

| Resource | Consumer Gmail | Google Workspace | This system's usage |
|---|---|---|---|
| **Email recipients / day** | **100** | **1,500** | ≤ 3 per customer visit |
| Trigger total runtime / day | 90 min | 6 h | ~1 min (24 runs × ~2 s) |
| Single execution runtime | 6 min | 30 min | seconds |
| URL Fetch calls / day | 20,000 | 100,000 | 0 |
| Spreadsheet cells | 10 M | 10 M | ~100 k at 10k rows |
| Custom function calls / day | 20,000 | — | 0 |
| Deployments per project | 20 (versioned) | 20 | 2–3 |

**The one number that matters is 100.** It is a *recipient* count, not an email count, and it
resets at midnight in the script's time zone. A busy day of 40 visits × 3 touches = 120
recipients would fail from Touch 2 onward; the engine logs the failure and leaves those rows
untouched, so the following day's run retries them (now late, but not lost).

### 7.4 `no-cors` behaviour

`rate.html` uses `fetch(url, { mode: 'no-cors' })` because Apps Script Web Apps do not send
CORS headers and cannot answer a preflight `OPTIONS` request.

| Consequence | Detail |
|---|---|
| Response is **opaque** | `response.status` is `0`, `response.ok` is `false`, the body is unreadable. The client cannot know whether the write succeeded |
| Optimistic UI | The page shows the success panel immediately after the `fetch` promise resolves, not after the server confirms |
| Silent failure modes | Wrong deployment URL, "Anyone" not set, or quota exhausted all look identical to the customer: success |
| No retry | A dropped request is lost — there is no queue |
| Verified by | The operator, in the sheet — that is why §5.4 exists |

If delivery confirmation ever becomes a requirement, the fix is not `no-cors` gymnastics but a
small proxy (Cloudflare Worker) or an Apps Script `HtmlService` page served from
`script.google.com` itself, where same-origin `fetch` works and returns JSON.

### 7.5 Caching

| Layer | Behaviour | Fix |
|---|---|---|
| GitHub Pages CDN | Static files are cached ~10 minutes (and the HTML is revalidated on push) | Hard refresh: **Ctrl + Shift + R** (⌘ + Shift + R), or append `?v=2` |
| Browser bfcache | Returning to the portal can restore a stale render | the Refresh button in the header |
| Apps Script `/exec` | GET responses are not cached by Apps Script, but browsers may cache a 200 for identical URLs | `apiGet` already sets `cache: 'no-store'` |
| WhatsApp / Gmail link previews | OG data is cached aggressively (hours to weeks) | change the `og:image` filename when the banner changes |
| Service worker | none registered — no offline behaviour to invalidate | — |

**Operator rule:** after editing any HTML file, reload with a hard refresh *before*
concluding that a change did not work. Half of all "the page is broken" reports are a cached
`portal.html` pointing at an old deployment.

### 7.6 Other known limitations

| Limitation | Detail | Workaround |
|---|---|---|
| `Status` typo restarts the sequence | `getFollowUpStage_` maps unknown strings to stage 0 | never edit `Status` by hand; if you must, use the exact strings from §3.3 |
| Rating lost if the email is not in `Customers` | `updateCustomerRating_` matches by email only | keep emails normalised (lowercase) at check-in time |
| Duplicate check-ins create duplicate rows | the portal always appends | intentional (one row per visit); bottom-up matching handles it |
| No unsubscribe / opt-out | every customer in the sheet gets up to 3 emails | delete the email or set `Status` to a terminal value to stop outreach |
| No bounce handling | a hard bounce looks like a successful send | monitor the inbox for bounces during the trial |
| No time-zone configuration | dates come from the script's project time zone | set the Sheet's time zone to the client's city |
| Single tenant per deployment | one `CONFIG`, one sheet, one business name per script | one deployment per client (the whole point of §6) |
| 30-row portal window | `renderCustomers` slices to the newest 30 | the sheet is the full record |
| Full-sheet read per dashboard call | `readCustomers_` reads every row each refresh | fine to ~10k rows; archive yearly |
| Deployment URL changes on "New deployment" | only "New version" keeps the URL | always use *Manage deployments → New version* when editing |
| Formula column J is written once | rows added outside the portal have no WhatsApp link | the portal's per-card button covers it |
| `statusCode` ignored | every response is HTTP 200 | branch on the JSON `status` field |
| `og:image` is absolute | a fork shows the original client's banner | update the URL and regenerate (§2.7) |

### 7.7 Hardening checklist (optional, in priority order)

1. **Rotate the PIN per client** and never reuse the shipped `1234` in production.
2. **Long token instead of a PIN** — replace `PORTAL_PIN` with a 32-char random string; the
   portal's 4-box input becomes a single password field with `type="password"`.
3. **Store the token in Script Properties**, not in `Code.gs`, so the deployed source no
   longer contains it.
4. **Split the webhook from the portal** into two deployments so the anonymous endpoint
   cannot reach `addCustomer`/`updatePhone`.
5. **Rate-limit writes** with a `CacheService` counter keyed by day; reject more than N
   check-ins per hour.
6. **Restrict the sheet** — `Viewer` for staff, `Editor` for the owner only.
7. **Keep the repo private** if the client's review link must not be public.
8. **Log to a `Portal_Audit` tab** (who, what, when) if the client needs an audit trail.

---

## 8. Troubleshooting Matrix

### 8.1 Symptom → root cause → 30-second fix

| # | Symptom | Most likely root cause | 30-second fix |
|---|---|---|---|
| 1 | Portal shows the amber **"Web App URL is not set"** banner, console never appears | `APPS_SCRIPT_WEBHOOK_URL` still contains `YOUR_WEB_APP_ID` (or is empty) | Edit `portal.html`, paste the `/exec` URL, hard refresh |
| 2 | Portal unlocks but **every KPI card shows `0`** | The webhook answered but `Customers` is empty — or you are looking at the wrong sheet | Open the sheet the script is bound to; check that tab `Customers` has data below row 1 |
| 3 | `wa.me` link **404s / "phone number shared via url is invalid"** | Phone saved without country code, or the `https://wa.me/` slash is missing/duplicated | Column I must read `91XXXXXXXXXX` (no `+`, no spaces). Fix the number, tap again |
| 4 | WhatsApp opens with **`Hi %20`** or a mangled message | The message was built with `URLSearchParams` (`+` for spaces) instead of `encodeURIComponent` | Already correct in `portal.html`; if you edited it, restore `encodeURIComponent` |
| 5 | **Duplicate / wrong row updated** after a rating | Same email on several rows; someone edited a row by hand | Expected: the engine updates the **last** matching row. Delete the duplicate row if it is stale |
| 6 | **Stale page** — edits to `portal.html` do nothing | GitHub Pages CDN cache (~10 min) or browser cache | **Ctrl + Shift + R**; confirm the commit landed on `main` |
| 7 | Email never arrives for a 3-hour-old visit | Trigger missing, or `Status` is already terminal, or the row's email is invalid | *Triggers* panel → hourly trigger present? Run `testRun()` and read *Executions* |
| 8 | `testRun()` reports `errors: N` | Daily email quota exhausted (100 recipients) | Wait for the midnight reset, or move the trial to its own Gmail account (§6.2) |
| 9 | Everything was working, then **all sends stopped** after re-deploy | A **New deployment** created a new URL; the pages still hold the old one | *Manage deployments → New version* keeps the URL; otherwise update both HTML files |
| 10 | `/exec` returns an **HTML login page** instead of JSON | *Who has access* is not **Anyone**, or the deployment is on an old version | Redeploy with *Execute as: Me*, *Who has access: Anyone* |
| 11 | Portal shows **"Unexpected response from the Web App…"** toast | Same as #10 — the response was HTML, not JSON | Same fix; verify by pasting the URL in a browser first |
| 12 | `{"status":"error","code":"unauthorized"}` | The PIN in `Code.gs` and the PIN typed in the portal differ | Check `CONFIG.PORTAL_PIN` (leading zeros matter — keep the column as text) |
| 13 | 5★ tap does **not** redirect to Google | `GOOGLE_REVIEW_LINK` is wrong, or the browser blocked the `setTimeout` navigation | Open `rate.html` and tap 5★ with devtools open; check the console for the `href` |
| 14 | 1–3★ submission shows success but **nothing in the sheet** | `no-cors` hid a failed write: wrong URL, wrong tab name, or quota | Submit again from the same page while watching *Executions*; verify tab name `Private_Feedback` exactly |
| 15 | Owner alert never arrives | `OWNER_EMAIL` blank (falls back to the *effective user*, which can be empty for anonymous executions) | Set `OWNER_EMAIL` explicitly and check spam |
| 16 | `Private_Feedback` contains the row but `Customers` was not updated | The email did not match any `Customers` row | Fix the email casing/typo in `Customers`, then re-submit or edit `Rating_Clicked` manually |
| 17 | QR poster prints **blank / no QR** | cdnjs blocked, or the page was printed before the QR rendered | Wait for the QR to appear on screen, then print; or open the file locally with an internet connection |
| 18 | Printed poster comes out **A4 with big white margins** | The browser scaled the page | Print dialog: *Paper size: A5*, *Margins: None*, *Scale: 100%*, *Background graphics: on* |
| 19 | WhatsApp preview shows **no image** for `rate.html` | `og:image` is relative, or the PNG is not committed yet, or the preview is cached | Use the absolute Pages URL; hard-refresh the PNG URL; re-share with a `?v=2` suffix |
| 20 | `ReferenceError: _ is not defined` / `Script function not found` after pasting | The paste truncated `Code.gs`, or the file was saved as `Code.gs.txt` | Re-paste the entire file; confirm the project has exactly one `doGet` and one `doPost` |
| 21 | Trigger runs twice per hour | `createHourlyTrigger()` was run in two different projects, or a duplicate trigger exists | *Triggers* panel: delete extras; re-run `createHourlyTrigger()` (it self-cleans per project) |
| 22 | Ratings arrive but `Status` stays `Request Sent` | `Rating_Clicked` was written but the email did not match (see #16) | Check column B casing; the status write happens in the same call as the match |
| 23 | Portal works on desktop, **fails on the receptionist's phone** | The WhatsApp popup was blocked because `window.open` ran after `await` | The shipped code opens the tab synchronously in the submit handler — do not "simplify" that order |
| 24 | Sheet shows `#NAME?` in column J | `ENCODEURL`/`HYPERLINK` pasted into a locale that localises function names | Rewrite the formula in the sheet's UI language, or re-create the row through the portal |

### 8.2 Sixty-second diagnostics

| Goal | Command / action |
|---|---|
| Is the deployment alive? | Open `<exec-url>` with no parameters → expect `{"status":"ok",…}` |
| Is the PIN right? | `<exec-url>?action=dashboard&pin=<pin>` → `"status":"ok"` vs `"code":"unauthorized"` |
| Did the engine run? | Apps Script → **Executions** → filter `checkAndSendReviewRequests` → read the summary line |
| Why did this row not get an email? | Compare `Hours since Visit_Timestamp` with `[2, 48, 72]` for the row's `Status` stage |
| Is the sheet the right sheet? | Health check's `"business"` field must match the client; if not, `CONFIG` points elsewhere |
| Which version is deployed? | *Manage deployments* shows the version number and its creation date |

### 8.3 Escalation ladder

| Level | Trigger | Action |
|---|---|---|
| **L1 — self-service** | any row in §8.1 | apply the 30-second fix; re-run the §5.4 acceptance test |
| **L2 — operator** | two consecutive failed acceptance tests | re-run §5.2 from step 6 (redeploy), keeping the sheet untouched |
| **L3 — rebuild** | corruption of the script project or sheet schema | clone the sheet again, paste `Code.gs`, redeploy, repoint the pages (≈10 min, §5) |
| **L4 — architectural** | quota ceiling reached, or a client needs multi-location/multi-user | move the backend to a paid runtime (Firebase/Cloud Run) or a Workspace account with 1,500 emails/day |

---

**Document control**

| Item | Detail |
|---|---|
| Version | 1.0 — tracks `Code.gs` v2.0.0 |
| Owner | Smart Pursuit Automation |
| Source of truth | `review-engine/Code.gs`, `portal.html`, `rate.html`, `qr-poster.html`, `generate_og_banner.py` |
| Generated by | `docs/build_docs.py` — edit the Markdown, never the PDF |
| Typography | Inter (SIL OFL 1.1, `sales/fonts/`) · DejaVu Sans Mono (Bitstream Vera licence, `docs/fonts/`) |
| Regenerate | `python3 docs/build_docs.py` |
| Review cadence | re-read §7 (quotas, limits) whenever Google changes a free-tier limit, and §3 whenever a column is added |

**End of manual.** Everything above describes the system as committed in this repository; if the
code and this document ever disagree, the code wins — then fix the document.
