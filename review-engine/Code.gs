/**
 * ============================================================
 * Automated Google Review & Reputation Engine
 * + Receptionist Front-Desk Portal API
 * ============================================================
 * Google Apps Script — bound to the "Client - Google Review Engine" Sheet
 *
 * What it does
 * ------------
 * 1. 3-TOUCH FOLLOW-UP ENGINE (checkAndSendReviewRequests)
 *    Runs hourly via a time-based trigger and walks every customer through
 *    three emails, timed from their Visit_Timestamp:
 *
 *      Touch 1  INITIAL_DELAY_HOURS  (2 h)   → "How did we do?"
 *      Touch 2  FOLLOWUP_1_HOURS     (48 h)  → gentle reminder
 *      Touch 3  FOLLOWUP_2_HOURS     (72 h)  → last call
 *
 *    Each touch is idempotent: progress is tracked in the `Status` column
 *    and stamped into `Last_Contacted`, so a customer never gets the same
 *    email twice — even if the trigger overlaps or the script is re-run.
 *
 * 2. PRIVATE FEEDBACK WEBHOOK (doPost)
 *    `rate.html` POSTs 1–3 star feedback here → logged to
 *    `Private_Feedback`, `Customers` updated, owner alerted instantly.
 *
 * 3. FRONT-DESK PORTAL API (doGet)
 *    `action=dashboard`   (pin) → { status, customers: [...], feedback: [...] }
 *    `action=addCustomer` (pin) → appends a check-in, returns { status }
 *    no action            → health check JSON
 *
 * Setup (one-time)
 * ----------------
 * 1. Open the Sheet: https://docs.google.com/spreadsheets/d/1Kggw-52yZDzl9LeO_Nb5IuPgXL4JjHohJbWyVTc0Mlo/edit
 * 2. Extensions → Apps Script → paste this file as `Code.gs`.
 * 3. Deploy → New deployment → Web app:
 *      Execute as: Me | Who has access: Anyone
 *    Copy the Web App URL into `rate.html` and `portal.html` as
 *    APPS_SCRIPT_WEBHOOK_URL.
 * 4. Run `createHourlyTrigger()` once (authorise when prompted).
 *
 * Sheet layout
 * ------------
 * Customers!A1:J1
 *   Customer_Name | Email | Service_Taken | Visit_Timestamp |
 *   Review_Request_Sent | Rating_Clicked | Status | Last_Contacted |
 *   Phone | WhatsApp_Action
 *
 * Private_Feedback!A1:E1
 *   Timestamp | Customer_Name | Email | Star_Rating | Feedback_Message
 *
 * @author Pydimamba Reading Hall
 * @version 2.0.0
 */

// ─────────────────────────────────────────────────────────────
// CONFIG — edit these before deploying
// ─────────────────────────────────────────────────────────────
const CONFIG = {
  // Bound spreadsheet ("Client - Google Review Engine").
  SPREADSHEET_ID: '1Kggw-52yZDzl9LeO_Nb5IuPgXL4JjHohJbWyVTc0Mlo',

  // 3-Touch Follow-Up engine — hours after Visit_Timestamp.
  INITIAL_DELAY_HOURS: 2,
  FOLLOWUP_1_HOURS: 48,
  FOLLOWUP_2_HOURS: 72,

  // Public Google review link — 4–5 star customers land here.
  GOOGLE_REVIEW_LINK: 'https://' + 'g.page/r/CXKZa42Zsh1jEBM/review',

  // Public URL of rate.html — the link inside every follow-up email.
  RATE_PAGE_URL: 'https://' + 'vamsy16.github.io/Smart-Pursuit-Automation/review-engine/rate.html',

  // Owner alert inbox (1–3 star complaints + "we recovered this customer").
  OWNER_EMAIL: 'smartpursuit3@gmail.com',

  BUSINESS_NAME: 'Pydimamba Reading Hall',
  BUSINESS_TAGLINE: 'A quiet, disciplined space to focus & succeed.',

  // Front-desk portal PIN (client sends it as `pin` on every portal call).
  PORTAL_PIN: '1234',

  // Sheet names (do not rename without updating this config).
  CUSTOMERS_SHEET: 'Customers',
  FEEDBACK_SHEET: 'Private_Feedback',

  // Column indexes (1-based) for the Customers sheet.
  COL: {
    CUSTOMER_NAME: 1,
    EMAIL: 2,
    SERVICE_TAKEN: 3,
    VISIT_TIMESTAMP: 4,
    REVIEW_REQUEST_SENT: 5,
    RATING_CLICKED: 6,
    STATUS: 7,
    LAST_CONTACTED: 8,
    PHONE: 9,
    WHATSAPP_ACTION: 10,
  },

  // Status labels written by the engine (also drive follow-up stage).
  STATUS: {
    PENDING: 'Pending',
    SENT: 'Request Sent',
    FOLLOWUP_1: 'Follow-Up 1 Sent',
    FOLLOWUP_2: 'Follow-Up 2 Sent',
    GOOGLE: 'Redirected to Google',
    PRIVATE: 'Private Feedback Received',
  },
};

// ─────────────────────────────────────────────────────────────
// 1. 3-TOUCH FOLLOW-UP ENGINE
// ─────────────────────────────────────────────────────────────

/**
 * Walks every customer through the 3-touch sequence.
 *
 * For each row it works out which touch (if any) is due right now:
 *   stage 0 (Pending / no status) → Touch 1 at INITIAL_DELAY_HOURS
 *   stage 1 (Request Sent)        → Touch 2 at FOLLOWUP_1_HOURS
 *   stage 2 (Follow-Up 1 Sent)    → Touch 3 at FOLLOWUP_2_HOURS
 *   stage 3 (Follow-Up 2 Sent / Redirected to Google / Private Feedback)
 *                                 → finished, never contacted again
 *
 * Customers who already left a rating are skipped entirely.
 *
 * @return {Object} Summary { checked, sent, waiting, skipped, errors, touches }
 */
function checkAndSendReviewRequests() {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(10000)) {
    Logger.log('checkAndSendReviewRequests: another execution is running, skipping.');
    return { checked: 0, sent: 0, waiting: 0, skipped: 0, errors: 0, touches: { 1: 0, 2: 0, 3: 0 } };
  }

  const summary = { checked: 0, sent: 0, waiting: 0, skipped: 0, errors: 0, touches: { 1: 0, 2: 0, 3: 0 } };

  try {
    const ss = getSpreadsheet_();
    const sheet = ss.getSheetByName(CONFIG.CUSTOMERS_SHEET);
    if (!sheet) {
      Logger.log('ERROR: sheet "' + CONFIG.CUSTOMERS_SHEET + '" not found.');
      return summary;
    }

    const lastRow = sheet.getLastRow();
    if (lastRow < 2) return summary;

    const width = CONFIG.COL.WHATSAPP_ACTION;
    const data = sheet.getRange(2, 1, lastRow - 1, width).getValues();
    const now = new Date();

    for (let i = 0; i < data.length; i++) {
      const rowNum = i + 2; // 1-based sheet row
      const row = data[i];
      summary.checked++;

      const customerName = String(row[CONFIG.COL.CUSTOMER_NAME - 1] || '').trim();
      const email = String(row[CONFIG.COL.EMAIL - 1] || '').trim();
      const serviceTaken = String(row[CONFIG.COL.SERVICE_TAKEN - 1] || '').trim();
      const visitRaw = row[CONFIG.COL.VISIT_TIMESTAMP - 1];
      const ratingRaw = row[CONFIG.COL.RATING_CLICKED - 1];
      const status = String(row[CONFIG.COL.STATUS - 1] || '').trim();
      const reviewSent = isTruthy_(row[CONFIG.COL.REVIEW_REQUEST_SENT - 1]);

      // No usable email → email-only engine can't reach this row.
      if (!email || !isValidEmail_(email)) {
        summary.skipped++;
        continue;
      }

      // Already rated → the funnel is complete, stop all outreach.
      const rating = parseInt(ratingRaw, 10);
      if (!isNaN(rating) && rating > 0) {
        summary.skipped++;
        continue;
      }

      const visitDate = toDate_(visitRaw);
      if (!visitDate || isNaN(visitDate.getTime())) {
        summary.skipped++;
        continue;
      }

      // Which touch is next for this row?
      let stage = getFollowUpStage_(status);
      // Legacy safety net: "sent" flag set but status never updated.
      if (stage === 0 && reviewSent) stage = 1;
      if (stage >= 3) {
        summary.skipped++; // sequence finished
        continue;
      }

      const hoursSinceVisit = (now.getTime() - visitDate.getTime()) / 3600000;
      const dueAt = [CONFIG.INITIAL_DELAY_HOURS, CONFIG.FOLLOWUP_1_HOURS, CONFIG.FOLLOWUP_2_HOURS][stage];

      if (hoursSinceVisit < dueAt) {
        summary.waiting++;
        continue;
      }

      const touch = stage + 1; // 1, 2 or 3

      try {
        sendReviewRequestEmail_(customerName, email, serviceTaken, touch);

        const nextStatus = [CONFIG.STATUS.SENT, CONFIG.STATUS.FOLLOWUP_1, CONFIG.STATUS.FOLLOWUP_2][stage];
        sheet.getRange(rowNum, CONFIG.COL.REVIEW_REQUEST_SENT).setValue(true);
        sheet.getRange(rowNum, CONFIG.COL.LAST_CONTACTED).setValue(now);
        sheet.getRange(rowNum, CONFIG.COL.STATUS).setValue(nextStatus);

        summary.sent++;
        summary.touches[touch]++;
        Logger.log('Touch ' + touch + ' sent to ' + email + ' (row ' + rowNum + ').');
      } catch (err) {
        summary.errors++;
        Logger.log('ERROR sending touch ' + touch + ' to ' + email + ' (row ' + rowNum + '): ' + err.message);
      }
    }
  } finally {
    lock.releaseLock();
  }

  Logger.log('checkAndSendReviewRequests complete: ' + JSON.stringify(summary));
  return summary;
}

/**
 * Maps the `Status` cell to the follow-up stage (0–3).
 * 0 = nothing sent yet · 3 = sequence finished.
 */
function getFollowUpStage_(status) {
  const s = String(status || '').trim().toLowerCase();

  if (s === CONFIG.STATUS.PRIVATE.toLowerCase() || s === CONFIG.STATUS.GOOGLE.toLowerCase()) return 3;
  if (s === CONFIG.STATUS.FOLLOWUP_2.toLowerCase()) return 3;
  if (s === CONFIG.STATUS.FOLLOWUP_1.toLowerCase()) return 2;
  if (s === CONFIG.STATUS.SENT.toLowerCase()) return 1;
  if (s === 'follow-up 1' || s === 'followup 1 sent') return 2;
  if (s === 'follow-up 2' || s === 'followup 2 sent') return 3;
  return 0; // Pending / blank / anything unrecognised
}

/**
 * Creates (or replaces) the hourly trigger for checkAndSendReviewRequests.
 * Run this ONCE after deployment.
 */
function createHourlyTrigger() {
  ScriptApp.getProjectTriggers().forEach(function (trigger) {
    if (trigger.getHandlerFunction() === 'checkAndSendReviewRequests') {
      ScriptApp.deleteTrigger(trigger);
    }
  });

  ScriptApp.newTrigger('checkAndSendReviewRequests')
    .timeBased()
    .everyHours(1)
    .create();

  Logger.log('Hourly trigger created for checkAndSendReviewRequests.');
}

/**
 * Manual test helper — run from the Apps Script editor to exercise the
 * 3-touch logic without waiting for the trigger.
 */
function testRun() {
  const result = checkAndSendReviewRequests();
  Logger.log('Test run result: ' + JSON.stringify(result));
  return result;
}

// ─────────────────────────────────────────────────────────────
// 2. WEBHOOK — private feedback from rate.html (1–3 stars)
// ─────────────────────────────────────────────────────────────

/**
 * Handles POST requests from rate.html.
 *
 * Accepts form-encoded (e.parameter) or JSON (e.postData.contents).
 * Fields: customer_name | email | star_rating | feedback_message.
 *
 * 1–3 ★ → log to Private_Feedback, update Customers, alert the owner.
 * 4–5 ★ → update Customers only (rate.html sends them to Google).
 *
 * @param {Object} e Apps Script event object.
 * @return {ContentService.TextOutput} JSON response.
 */
function doPost(e) {
  try {
    const payload = parsePostPayload_(e);

    const starRating = parseInt(
      payload.star_rating || payload.starRating || payload.rating || '0',
      10
    );

    if (!starRating || starRating < 1 || starRating > 5) {
      return jsonResponse_({ status: 'error', message: 'Invalid star_rating. Expected 1–5.' }, 400);
    }

    const customerName = String(
      payload.customer_name || payload.customerName || payload.name || ''
    ).trim();
    const email = String(payload.email || '').trim();
    const feedbackMessage = String(
      payload.feedback_message || payload.feedbackMessage || payload.message || ''
    ).trim();

    const ss = getSpreadsheet_();

    // Keep the Customers row accurate for the portal dashboard.
    updateCustomerRating_(ss, email, starRating);

    if (starRating <= 3) {
      logPrivateFeedback_(ss, customerName, email, starRating, feedbackMessage);
      alertOwner_(customerName, email, starRating, feedbackMessage);
      return jsonResponse_({
        status: 'success',
        action: 'private_feedback_logged',
        star_rating: starRating,
        message: 'Thank you for your feedback. Our team will reach out shortly.',
      });
    }

    return jsonResponse_({
      status: 'success',
      action: 'redirect_to_google',
      star_rating: starRating,
      google_review_link: CONFIG.GOOGLE_REVIEW_LINK,
    });
  } catch (err) {
    Logger.log('doPost ERROR: ' + err.message + '\n' + (err.stack || ''));
    return jsonResponse_({ status: 'error', message: 'Internal server error.' }, 500);
  }
}

// ─────────────────────────────────────────────────────────────
// 3. FRONT-DESK PORTAL API (GET)
// ─────────────────────────────────────────────────────────────

/**
 * Router for the receptionist portal.
 *
 *   ?action=dashboard&pin=1234
 *       → { status: 'ok', customers: [...], feedback: [...] }
 *   ?action=addCustomer&pin=1234&name=…&email=…&service=…&phone=…
 *       → { status: 'ok' }
 *   ?action=updatePhone&pin=1234&row=3&phone=9876543210
 *       → { status: 'ok', phone: '919876543210' }
 *       (writes Column I on an existing customer who had no number)
 *   (no action)
 *       → health check JSON
 *
 * @param {Object} e Apps Script event object.
 * @return {ContentService.TextOutput} JSON response.
 */
function doGet(e) {
  const params = (e && e.parameter) || {};
  const action = String(params.action || '').trim();

  if (params.star_rating || params.rating) {
    return doPost(e);
  }

  try {
    if (action === 'dashboard') {
      if (!isValidPin_(params.pin)) return unauthorized_();

      const ss = getSpreadsheet_();
      return jsonResponse_({
        status: 'ok',
        business: CONFIG.BUSINESS_NAME,
        customers: readCustomers_(ss),
        feedback: readFeedback_(ss),
      });
    }

    if (action === 'addCustomer') {
      if (!isValidPin_(params.pin)) return unauthorized_();

      const name = String(params.name || params.customer_name || '').trim();
      const email = String(params.email || '').trim();
      const service = String(params.service || params.service_taken || '').trim();
      const phone = normalizePhone_(params.phone || params.whatsapp || '');

      if (!name) {
        return jsonResponse_({ status: 'error', message: 'Customer name is required.' }, 400);
      }
      if (email && !isValidEmail_(email)) {
        return jsonResponse_({ status: 'error', message: 'Invalid email address.' }, 400);
      }

      const ss = getSpreadsheet_();
      const sheet = ss.getSheetByName(CONFIG.CUSTOMERS_SHEET);
      if (!sheet) {
        return jsonResponse_({ status: 'error', message: 'Customers sheet not found.' }, 500);
      }

            // [name, email, service, now, 0, '', 'Pending', '', phone]
      sheet.appendRow([
        name,
        email,
        service,
        new Date(),
        0,
        '',
        CONFIG.STATUS.PENDING,
        '',
        phone,
      ]);

      const newRow = sheet.getLastRow();
      const waFormula = '=IF(I' + newRow + '="","",HYPERLINK("https://wa.me"&CHAR(47)&I' + newRow + '&"?text="&ENCODEURL("Hi *"&A' + newRow + '&"*,"&CHAR(10)&CHAR(10)&"Thank you for visiting *' + CONFIG.BUSINESS_NAME + '*!"&CHAR(10)&CHAR(10)&"How was your experience with us? Tap a star below (takes just 15 seconds):"&CHAR(10)&"-> ' + CONFIG.RATE_PAGE_URL + '?name="&ENCODEURL(A' + newRow + ')&"&email="&ENCODEURL(B' + newRow + ')),"📲 Send WhatsApp"))';
      sheet.getRange(newRow, CONFIG.COL.WHATSAPP_ACTION).setFormula(waFormula);

      Logger.log('Portal check-in: ' + name + ' (' + phone + ')');
      return jsonResponse_({ status: 'ok', message: 'Customer added.', phone: phone });
    }


    if (action === 'updatePhone') {
      if (!isValidPin_(params.pin)) return unauthorized_();

      const row = parseInt(params.row, 10);
      const phone = normalizePhone_(params.phone || params.whatsapp || '');

      if (!row || row < 2) {
        return jsonResponse_({ status: 'error', message: 'Invalid row.' }, 400);
      }
      if (phone.length < 10 || phone.length > 15) {
        return jsonResponse_({ status: 'error', message: 'Invalid phone number.' }, 400);
      }

      const ss = getSpreadsheet_();
      const sheet = ss.getSheetByName(CONFIG.CUSTOMERS_SHEET);
      if (!sheet) {
        return jsonResponse_({ status: 'error', message: 'Customers sheet not found.' }, 500);
      }
      if (row > sheet.getLastRow()) {
        return jsonResponse_({ status: 'error', message: 'Row ' + row + ' does not exist.' }, 400);
      }

      sheet.getRange(row, CONFIG.COL.PHONE).setValue(phone);

      Logger.log('Portal phone update: row ' + row + ' → ' + phone);
      return jsonResponse_({ status: 'ok', phone: phone });
    }

    // No action → health check.
    return jsonResponse_({
      status: 'ok',
      engine: 'Automated Google Review & Reputation Engine',
      business: CONFIG.BUSINESS_NAME,
      version: '2.0.0',
      timestamp: new Date().toISOString(),
      sheets: [CONFIG.CUSTOMERS_SHEET, CONFIG.FEEDBACK_SHEET],
      actions: ['dashboard', 'addCustomer', 'updatePhone'],
    });
  } catch (err) {
    Logger.log('doGet ERROR: ' + err.message + '\n' + (err.stack || ''));
    return jsonResponse_({ status: 'error', message: 'Internal server error.' }, 500);
  }
}

/** True when the supplied PIN matches CONFIG.PORTAL_PIN. */
function isValidPin_(pin) {
  return String(pin == null ? '' : pin).trim() === String(CONFIG.PORTAL_PIN);
}

/** Standard rejection payload for a bad/missing PIN. */
function unauthorized_() {
  return jsonResponse_({ status: 'error', code: 'unauthorized', message: 'Invalid PIN.' }, 401);
}

/**
 * Reads every row of the Customers tab into plain objects for the portal.
 * @return {Array<Object>}
 */
function readCustomers_(ss) {
  const sheet = ss.getSheetByName(CONFIG.CUSTOMERS_SHEET);
  if (!sheet) return [];

  const lastRow = sheet.getLastRow();
  if (lastRow < 2) return [];

  const values = sheet.getRange(2, 1, lastRow - 1, CONFIG.COL.WHATSAPP_ACTION).getValues();
  const out = [];

  for (let i = 0; i < values.length; i++) {
    const r = values[i];
    const name = String(r[CONFIG.COL.CUSTOMER_NAME - 1] || '').trim();

    // Skip blank padding rows.
    if (!name) continue;

    out.push({
      row: i + 2,
      name: name,
      email: String(r[CONFIG.COL.EMAIL - 1] || '').trim(),
      service: String(r[CONFIG.COL.SERVICE_TAKEN - 1] || '').trim(),
      visit: toIsoOrRaw_(r[CONFIG.COL.VISIT_TIMESTAMP - 1]),
      reviewSent: isTruthy_(r[CONFIG.COL.REVIEW_REQUEST_SENT - 1]),
      rating: toRatingOrNull_(r[CONFIG.COL.RATING_CLICKED - 1]),
      status: String(r[CONFIG.COL.STATUS - 1] || '').trim(),
      lastContacted: toIsoOrRaw_(r[CONFIG.COL.LAST_CONTACTED - 1]),
      phone: String(r[CONFIG.COL.PHONE - 1] || '').trim(),
    });
  }

  return out;
}

/**
 * Reads every row of the Private_Feedback tab for the portal.
 * @return {Array<Object>}
 */
function readFeedback_(ss) {
  const sheet = ss.getSheetByName(CONFIG.FEEDBACK_SHEET);
  if (!sheet) return [];

  const lastRow = sheet.getLastRow();
  if (lastRow < 2) return [];

  const values = sheet.getRange(2, 1, lastRow - 1, 5).getValues();
  const out = [];

  for (let i = 0; i < values.length; i++) {
    const r = values[i];
    const name = String(r[1] || '').trim();
    const message = String(r[4] || '').trim();
    if (!name && !message) continue;

    out.push({
      timestamp: toIsoOrRaw_(r[0]),
      name: name || 'Anonymous',
      email: String(r[2] || '').trim(),
      rating: toRatingOrNull_(r[3]),
      message: message,
    });
  }

  return out;
}

// ─────────────────────────────────────────────────────────────
// Internal helpers
// ─────────────────────────────────────────────────────────────

/** Returns the bound spreadsheet, or opens it by ID if unbound. */
function getSpreadsheet_() {
  const bound = SpreadsheetApp.getActiveSpreadsheet();
  if (bound) return bound;
  return SpreadsheetApp.openById(CONFIG.SPREADSHEET_ID);
}

/**
 * Sends one of the three follow-up emails.
 *
 * @param {string} customerName
 * @param {string} email
 * @param {string} serviceTaken
 * @param {number} touch 1 = initial, 2 = first follow-up, 3 = last call
 */
function sendReviewRequestEmail_(customerName, email, serviceTaken, touch) {
  const firstName = (customerName || 'there').split(' ')[0];
  const rateUrl = buildRateUrl_(customerName, email);
  const biz = CONFIG.BUSINESS_NAME;

  const COPY = {
    1: {
      subject: 'How was your experience with ' + biz + '?',
      lead: 'Thank you for choosing ' + biz + (serviceTaken ? ' for ' + serviceTaken : '') + '.',
      pitch: 'We would love to hear how we did. It takes less than 30 seconds:',
      cta: '⭐ Rate Your Experience',
      sign: 'Thank you so much for your time!',
    },
    2: {
      subject: 'A quick reminder — how did we do at ' + biz + '?',
      lead: 'A couple of days ago you visited us' + (serviceTaken ? ' for ' + serviceTaken : '') + '.',
      pitch: 'Your honest feedback helps us improve. It really does take less than 30 seconds:',
      cta: '⭐ Share Your Feedback',
      sign: 'We appreciate you taking a moment.',
    },
    3: {
      subject: 'Last chance to share your feedback — ' + biz,
      lead: 'This is our final nudge, promise!',
      pitch: 'If you have 30 seconds, your rating helps us serve you and other guests better:',
      cta: '⭐ Rate Us in 15 Seconds',
      sign: 'Thank you for staying with us.',
    },
  };

  const copy = COPY[touch] || COPY[1];

  const body = [
    'Hi ' + firstName + ',',
    '',
    copy.lead,
    '',
    copy.pitch,
    '',
    rateUrl,
    '',
    copy.sign,
    '',
    '— The ' + biz + ' Team',
    CONFIG.BUSINESS_TAGLINE,
  ].join('\n');

  const htmlBody = [
    '<div style="font-family:Arial,sans-serif;max-width:560px;margin:0 auto;color:#1f2937;line-height:1.6;">',
    '<h2 style="color:#111827;margin-bottom:4px;">Hi ' + escapeHtml_(firstName) + ',</h2>',
    '<p>' + escapeHtml_(copy.lead) + '</p>',
    '<p>' + escapeHtml_(copy.pitch) + '</p>',
    '<p style="text-align:center;margin:24px 0;">',
    '<a href="' + escapeHtml_(rateUrl) + '" style="display:inline-block;background:#f59e0b;color:#111827;' +
      'font-weight:bold;text-decoration:none;padding:14px 32px;border-radius:9999px;font-size:16px;">' +
      escapeHtml_(copy.cta) + '</a></p>',
    '<p>' + escapeHtml_(copy.sign) + '</p>',
    '<p style="color:#6b7280;font-size:14px;">— The ' + escapeHtml_(biz) + ' Team<br>' +
      escapeHtml_(CONFIG.BUSINESS_TAGLINE) + '</p>',
    '</div>',
  ].join('');

  MailApp.sendEmail({
    to: email,
    subject: copy.subject,
    body: body,
    htmlBody: htmlBody,
    name: biz,
  });
}

/** Appends a private complaint to the Private_Feedback tab. */
function logPrivateFeedback_(ss, customerName, email, starRating, feedbackMessage) {
  const sheet = ss.getSheetByName(CONFIG.FEEDBACK_SHEET);
  if (!sheet) {
    Logger.log('ERROR: sheet "' + CONFIG.FEEDBACK_SHEET + '" not found.');
    return;
  }
  sheet.appendRow([
    new Date(),
    customerName || 'Anonymous',
    email || '',
    starRating,
    feedbackMessage || '',
  ]);
  Logger.log('Private feedback logged: ' + starRating + '★ from ' + (email || customerName));
}

/** Updates Rating_Clicked + Status on the matching Customers row (by email). */
function updateCustomerRating_(ss, email, starRating) {
  if (!email) return;
  const sheet = ss.getSheetByName(CONFIG.CUSTOMERS_SHEET);
  if (!sheet) return;

  const lastRow = sheet.getLastRow();
  if (lastRow < 2) return;

  const emails = sheet.getRange(2, CONFIG.COL.EMAIL, lastRow - 1, 1).getValues();
  const target = email.toLowerCase();

  for (let i = emails.length - 1; i >= 0; i--) {
    if (String(emails[i][0] || '').trim().toLowerCase() === target) {
      const rowNum = i + 2;
      sheet.getRange(rowNum, CONFIG.COL.RATING_CLICKED).setValue(starRating);
      sheet.getRange(rowNum, CONFIG.COL.STATUS).setValue(
        starRating <= 3 ? CONFIG.STATUS.PRIVATE : CONFIG.STATUS.GOOGLE
      );
      return;
    }
  }
}


/** Emails the owner an instant alert for 1–3 star feedback. */
function alertOwner_(customerName, email, starRating, feedbackMessage) {
  const ownerEmail = CONFIG.OWNER_EMAIL || Session.getActiveUser().getEmail();
  if (!ownerEmail) {
    Logger.log('No owner email configured — skipping alert.');
    return;
  }

  const subject = '⚠️ New ' + starRating + '-star private feedback — ' + (customerName || email || 'Anonymous');
  const body = [
    'A customer left private feedback (' + starRating + '/5 stars).',
    '',
    'Name:    ' + (customerName || '—'),
    'Email:   ' + (email || '—'),
    'Rating:  ' + starRating + ' / 5',
    '',
    'Feedback:',
    feedbackMessage || '(no message provided)',
    '',
    'This customer has NOT been sent to Google. Please reach out personally',
    'to resolve the issue before they post publicly.',
    '',
    'Sheet: https://docs.google.com/spreadsheets/d/' + CONFIG.SPREADSHEET_ID + '/edit',
  ].join('\n');

  MailApp.sendEmail({
    to: ownerEmail,
    subject: subject,
    body: body,
    name: CONFIG.BUSINESS_NAME + ' — Review Engine',
  });
  Logger.log('Owner alert sent to ' + ownerEmail);
}

/** Builds the rate.html URL with prefilled name/email query params. */
function buildRateUrl_(customerName, email) {
  const base = CONFIG.RATE_PAGE_URL;
  const sep = base.indexOf('?') === -1 ? '?' : '&';
  return base + sep +
    'name=' + encodeURIComponent(customerName || '') +
    '&email=' + encodeURIComponent(email || '');
}

/** Parses form-encoded or JSON POST bodies into a plain object. */
function parsePostPayload_(e) {
  if (e && e.postData && e.postData.contents) {
    const contents = String(e.postData.contents || '').trim();
    if (contents.charAt(0) === '{') {
      try {
        return JSON.parse(contents);
      } catch (parseErr) {
        Logger.log('JSON parse failed, falling back to e.parameter: ' + parseErr.message);
      }
    }
  }
  return (e && e.parameter) ? e.parameter : {};
}

/** Returns a JSON ContentService response. */
function jsonResponse_(obj, statusCode) {
  return ContentService.createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
}

/** Coerces a cell value to a Date, or null if not parseable. */
function toDate_(value) {
  if (value instanceof Date) return value;
  if (value === null || value === undefined || value === '') return null;
  const d = new Date(value);
  return isNaN(d.getTime()) ? null : d;
}

/** ISO string for Dates, raw value otherwise (portals format it). */
function toIsoOrRaw_(value) {
  if (value instanceof Date) return value.toISOString();
  if (value === null || value === undefined) return '';
  return String(value);
}

/** 1–5 for a numeric rating cell, otherwise null. */
function toRatingOrNull_(value) {
  const n = parseInt(value, 10);
  return isNaN(n) || n <= 0 ? null : n;
}

/** Normalises a phone number to international digits (India-first). */
function normalizePhone_(phone) {
  let digits = String(phone || '').replace(/\D/g, '');
  if (digits.indexOf('0') === 0) digits = digits.slice(1);
  if (digits.length === 10) digits = '91' + digits;
  return digits;
}

/** True for TRUE / true / "TRUE" / "Yes" / 1. */
function isTruthy_(value) {
  if (value === true) return true;
  const s = String(value || '').trim().toLowerCase();
  return s === 'true' || s === 'yes' || s === '1';
}

/** Basic email validation. */
function isValidEmail_(email) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(String(email || ''));
}

/** Escapes HTML special characters for safe email interpolation. */
function escapeHtml_(str) {
  return String(str || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}
