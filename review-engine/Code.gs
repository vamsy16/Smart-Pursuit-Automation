/**
 * ============================================================
 * Automated Google Review & Reputation Engine
 * ============================================================
 * Google Apps Script — bound to the "Client - Google Review Engine" Sheet
 *
 * What it does
 * ------------
 * 1. HOURLY CHECK (checkAndSendReviewRequests)
 *    - Reads the `Customers` tab every hour (via time-based trigger).
 *    - For every row where `Review_Request_Sent` is FALSE and
 *      `Visit_Timestamp` is >= 2 hours in the past, sends a personalised
 *      email with a link to `rate.html`.
 *    - Marks the row as sent (`Review_Request_Sent = TRUE`,
 *      `Status = "Request Sent"`).
 *
 * 2. PRIVATE FEEDBACK WEBHOOK (doPost)
 *    - `rate.html` POSTs 1–3 star feedback here.
 *    - Logs the complaint to the `Private_Feedback` tab.
 *    - Updates the matching `Customers` row (`Rating_Clicked`, `Status`).
 *    - Emails the owner an instant alert so they can recover the customer
 *      BEFORE a public negative review is posted.
 *
 * 3. HEALTH CHECK (doGet)
 *    - Returns JSON `{ status: "ok" }` so you can verify deployment.
 *
 * Setup (one-time)
 * ----------------
 * 1. Open the Sheet: https://docs.google.com/spreadsheets/d/1Kggw-52yZDzl9LeO_Nb5IuPgXL4JjHohJbWyVTc0Mlo/edit
 * 2. Extensions → Apps Script → paste this file as `Code.gs`.
 * 3. Edit CONFIG below (SPREADSHEET_ID, GOOGLE_REVIEW_LINK, RATE_PAGE_URL,
 *    OWNER_EMAIL, BUSINESS_NAME).
 * 4. Run `createHourlyTrigger()` once (authorise when prompted).
 * 5. Deploy → New deployment → Web app:
 *      Execute as: Me | Who has access: Anyone
 *    Copy the Web App URL into `rate.html` as APPS_SCRIPT_WEBHOOK_URL.
 * 6. Host `rate.html` (GitHub Pages / Netlify / Cloudflare Pages) and put
 *    its public URL into CONFIG.RATE_PAGE_URL.
 *
 * Sheet layout
 * ------------
 * Customers!A1:G1
 *   Customer_Name | Email | Service_Taken | Visit_Timestamp |
 *   Review_Request_Sent | Rating_Clicked | Status
 *
 * Private_Feedback!A1:E1
 *   Timestamp | Customer_Name | Email | Star_Rating | Feedback_Message
 *
 * @author Smart Pursuit Automation
 * @version 1.0.0
 */

// ─────────────────────────────────────────────────────────────
// CONFIG — edit these before deploying
// ─────────────────────────────────────────────────────────────
const CONFIG = {
  // ID of the "Client - Google Review Engine" spreadsheet.
  // Leave as-is if this script is bound to that Sheet (Extensions → Apps Script).
  // If unbound, paste the ID from the Sheet URL.
  SPREADSHEET_ID: '1Kggw-52yZDzl9LeO_Nb5IuPgXL4JjHohJbWyVTc0Mlo',

  // Your public Google review link (Google Business Profile → Get more reviews).
  // 4–5 star customers are redirected here from rate.html.
  GOOGLE_REVIEW_LINK: 'https://g.page/r/YOUR_GOOGLE_REVIEW_LINK',

  // Public URL of rate.html (e.g. https://vamsy16.github.io/Smart-Pursuit-Automation/review-engine/rate.html).
  // This link is emailed to customers 2 hours after their visit.
  RATE_PAGE_URL: 'https://vamsy16.github.io/Smart-Pursuit-Automation/review-engine/rate.html',

  // Owner alert inbox. Leave empty to use the script owner's Gmail.
  OWNER_EMAIL: '',

  BUSINESS_NAME: 'Smart Pursuit',
  BUSINESS_TAGLINE: 'We help local businesses grow with smart automation.',

  // Hours after Visit_Timestamp before the review request is sent.
  DELAY_HOURS: 2,

  // Sheet names (do not rename without updating this config).
  CUSTOMERS_SHEET: 'Customers',
  FEEDBACK_SHEET: 'Private_Feedback',

  // Column indexes (1-based) for Customers sheet.
  COL: {
    CUSTOMER_NAME: 1,
    EMAIL: 2,
    SERVICE_TAKEN: 3,
    VISIT_TIMESTAMP: 4,
    REVIEW_REQUEST_SENT: 5,
    RATING_CLICKED: 6,
    STATUS: 7,
  },
};

// ─────────────────────────────────────────────────────────────
// 1. HOURLY CHECK — email customers 2h after their visit
// ─────────────────────────────────────────────────────────────

/**
 * Checks the Customers sheet and emails every customer whose visit was
 * >= CONFIG.DELAY_HOURS ago and who has not yet received a request.
 *
 * Intended to run hourly via a time-based trigger created by
 * createHourlyTrigger(). Safe to run manually for testing.
 *
 * @return {Object} Summary { checked, sent, skipped, errors }
 */
function checkAndSendReviewRequests() {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(10000)) {
    Logger.log('checkAndSendReviewRequests: another execution is in progress, skipping.');
    return { checked: 0, sent: 0, skipped: 0, errors: 0 };
  }

  const summary = { checked: 0, sent: 0, skipped: 0, errors: 0 };

  try {
    const ss = getSpreadsheet_();
    const sheet = ss.getSheetByName(CONFIG.CUSTOMERS_SHEET);
    if (!sheet) {
      Logger.log('ERROR: sheet "' + CONFIG.CUSTOMERS_SHEET + '" not found.');
      return summary;
    }

    const lastRow = sheet.getLastRow();
    if (lastRow < 2) {
      Logger.log('No customer rows to check.');
      return summary;
    }

    const data = sheet.getRange(2, 1, lastRow - 1, 7).getValues();
    const now = new Date();
    const delayMs = CONFIG.DELAY_HOURS * 60 * 60 * 1000;

    for (let i = 0; i < data.length; i++) {
      const rowNum = i + 2; // sheet row number
      const row = data[i];
      summary.checked++;

      const customerName = String(row[CONFIG.COL.CUSTOMER_NAME - 1] || '').trim();
      const email = String(row[CONFIG.COL.EMAIL - 1] || '').trim();
      const serviceTaken = String(row[CONFIG.COL.SERVICE_TAKEN - 1] || '').trim();
      const visitRaw = row[CONFIG.COL.VISIT_TIMESTAMP - 1];
      const alreadySent = isTruthy_(row[CONFIG.COL.REVIEW_REQUEST_SENT - 1]);

      // Skip rows without a valid email or timestamp.
      if (!email || !isValidEmail_(email)) {
        summary.skipped++;
        continue;
      }
      if (alreadySent) {
        summary.skipped++;
        continue;
      }

      const visitDate = toDate_(visitRaw);
      if (!visitDate || isNaN(visitDate.getTime())) {
        summary.skipped++;
        continue;
      }

      // Only send once the delay has elapsed.
      if (now.getTime() - visitDate.getTime() < delayMs) {
        summary.skipped++;
        continue;
      }

      // Send the review request email.
      try {
        sendReviewRequestEmail_(customerName, email, serviceTaken);
        sheet.getRange(rowNum, CONFIG.COL.REVIEW_REQUEST_SENT).setValue(true);
        sheet.getRange(rowNum, CONFIG.COL.STATUS).setValue('Request Sent');
        summary.sent++;
        Logger.log('Review request sent to ' + email + ' (row ' + rowNum + ').');
      } catch (err) {
        summary.errors++;
        Logger.log('ERROR sending to ' + email + ' (row ' + rowNum + '): ' + err.message);
      }
    }
  } finally {
    lock.releaseLock();
  }

  Logger.log('checkAndSendReviewRequests complete: ' + JSON.stringify(summary));
  return summary;
}

/**
 * Creates (or replaces) an hourly time-based trigger for
 * checkAndSendReviewRequests. Run this ONCE after deployment.
 */
function createHourlyTrigger() {
  // Remove any existing triggers for this function to avoid duplicates.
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
 * Manual test helper — run from the Apps Script editor to verify the
 * hourly logic without waiting for the trigger.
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
 * Accepts both:
 *  - application/x-www-form-urlencoded (e.parameter) — used by rate.html
 *  - application/json (e.postData.contents)
 *
 * Expected fields (case-insensitive, underscores or camelCase):
 *  customer_name / customerName / name
 *  email
 *  star_rating / starRating / rating
 *  feedback_message / feedbackMessage / message
 *
 * Behaviour:
 *  - 1–3 stars → log to Private_Feedback, update Customers row,
 *    alert the owner by email.
 *  - 4–5 stars → update Customers row only (customer is redirected
 *    to Google by rate.html; no private log needed).
 *
 * @param {Object} e - Apps Script event object.
 * @return {ContentService.TextOutput} JSON response.
 */
function doPost(e) {
  try {
    const payload = parsePostPayload_(e);

    const customerName = String(
      payload.customer_name || payload.customerName || payload.name || ''
    ).trim();
    const email = String(payload.email || '').trim();
    const starRating = parseInt(payload.star_rating || payload.starRating || payload.rating || '0', 10);
    const feedbackMessage = String(
      payload.feedback_message || payload.feedbackMessage || payload.message || ''
    ).trim();

    if (!starRating || starRating < 1 || starRating > 5) {
      return jsonResponse_({ status: 'error', message: 'Invalid star_rating. Expected 1–5.' }, 400);
    }

    const ss = getSpreadsheet_();

    // Always update the Customers row so the dashboard stays accurate.
    updateCustomerRating_(ss, email, starRating);

    if (starRating >= 1 && starRating <= 3) {
      // Log the private complaint.
      logPrivateFeedback_(ss, customerName, email, starRating, feedbackMessage);
      // Alert the owner immediately.
      alertOwner_(customerName, email, starRating, feedbackMessage);
      return jsonResponse_({
        status: 'success',
        action: 'private_feedback_logged',
        star_rating: starRating,
        message: 'Thank you for your feedback. Our team will reach out shortly.',
      });
    }

    // 4–5 stars: customer is redirected to Google by rate.html.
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

/**
 * Health check — GET the Web App URL to confirm deployment.
 * Returns { status: "ok", business, timestamp }.
 */
function doGet(e) {
  return jsonResponse_({
    status: 'ok',
    engine: 'Automated Google Review & Reputation Engine',
    business: CONFIG.BUSINESS_NAME,
    timestamp: new Date().toISOString(),
    sheets: [CONFIG.CUSTOMERS_SHEET, CONFIG.FEEDBACK_SHEET],
  });
}

// ─────────────────────────────────────────────────────────────
// Internal helpers
// ─────────────────────────────────────────────────────────────

/** Returns the bound spreadsheet, or opens it by ID if unbound. */
function getSpreadsheet_() {
  const bound = SpreadsheetApp.getActiveSpreadsheet();
  if (bound) return bound;
  return SpreadsheetApp.openById(CONFIG.Spreadsheet_ID);
}

/** Builds the personalised review-request email and sends it. */
function sendReviewRequestEmail_(customerName, email, serviceTaken) {
  const firstName = (customerName || 'there').split(' ')[0];
  const rateUrl = buildRateUrl_(customerName, email);
  const subject = 'How was your experience with ' + CONFIG.BUSINESS_NAME + '?';

  const body = [
    'Hi ' + firstName + ',',
    '',
    'Thank you for choosing ' + CONFIG.BUSINESS_NAME +
      (serviceTaken ? ' for ' + serviceTaken : '') + '.',
    '',
    'We would love to hear how we did. It takes less than 30 seconds:',
    '',
    rateUrl,
    '',
    'Your honest feedback helps us serve you better — and helps other',
    'local customers find a team they can trust.',
    '',
    'Thank you so much for your time!',
    '',
    '— The ' + CONFIG.BUSINESS_NAME + ' Team',
    CONFIG.BUSINESS_TAGLINE,
  ].join('\n');

  const htmlBody = [
    '<div style="font-family:Arial,sans-serif;max-width:560px;margin:0 auto;color:#1f2937;line-height:1.6;">',
    '<h2 style="color:#111827;margin-bottom:4px;">Hi ' + escapeHtml_(firstName) + ',</h2>',
    '<p>Thank you for choosing <strong>' + escapeHtml_(CONFIG.BUSINESS_NAME) + '</strong>' +
      (serviceTaken ? ' for <strong>' + escapeHtml_(serviceTaken) + '</strong>' : '') + '.</p>',
    '<p>We would love to hear how we did. It takes less than 30 seconds:</p>',
    '<p style="text-align:center;margin:24px 0;">',
    '<a href="' + escapeHtml_(rateUrl) + '" style="display:inline-block;background:#f59e0b;color:#111827;' +
      'font-weight:bold;text-decoration:none;padding:14px 32px;border-radius:9999px;font-size:16px;">' +
      '⭐ Rate Your Experience</a></p>',
    '<p>Your honest feedback helps us serve you better — and helps other local customers ' +
      'find a team they can trust.</p>',
    '<p>Thank you so much for your time!</p>',
    '<p style="color:#6b7280;font-size:14px;">— The ' + escapeHtml_(CONFIG.BUSINESS_NAME) + ' Team<br>' +
      escapeHtml_(CONFIG.BUSINESS_TAGLINE) + '</p>',
    '</div>',
  ].join('');

  MailApp.sendEmail({
    to: email,
    subject: subject,
    body: body,
    htmlBody: htmlBody,
    name: CONFIG.BUSINESS_NAME,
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

  for (let i = 0; i < emails.length; i++) {
    if (String(emails[i][0] || '').trim().toLowerCase() === target) {
      const rowNum = i + 2;
      sheet.getRange(rowNum, CONFIG.COL.RATING_CLICKED).setValue(starRating);
      sheet.getRange(rowNum, CONFIG.COL.STATUS).setValue(
        starRating <= 3 ? 'Private Feedback Received' : 'Redirected to Google'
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
    'View all private feedback:',
    'https://docs.google.com/spreadsheets/d/' + CONFIG.Spreadsheet_ID + '/edit#gid=0',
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
  // JSON body (e.g. fetch with Content-Type: application/json).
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
  // Form-encoded body (e.parameter) — used by rate.html.
  return (e && e.parameter) ? e.parameter : {};
}

/** Returns a JSON ContentService response. */
function jsonResponse_(obj, statusCode) {
  const output = ContentService.createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
  // Note: Apps Script cannot set HTTP status codes on ContentService;
  // the status field inside the JSON is the source of truth.
  return output;
}

/** Coerces a cell value to a Date, or null if not parseable. */
function toDate_(value) {
  if (value instanceof Date) return value;
  if (value === null || value === undefined || value === '') return null;
  const d = new Date(value);
  return isNaN(d.getTime()) ? null : d;
}

/** True for TRUE / true / "TRUE" / "Yes" / 1. */
function isTruthy_(value) {
  if (value === true) return true;
  const s = String(value || '').trim().toLowerCase();
  return s === 'true' || s === 'yes' || s === '1';
}

/** Basic email validation. */
function isValidEmail_(email) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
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
