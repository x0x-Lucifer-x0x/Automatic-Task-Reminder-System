# ============================================================
# routes/cron.py
# Background job endpoints — called on a schedule (every 5 min).
#
# POST /api/cron/poll-emails     → fetch new Gmail emails, run Groq, save events
# POST /api/cron/send-notifications → send any due push notifications
#
# Both endpoints are protected by CRON_SECRET.
# In production, a service like cron-job.org calls these URLs.
# In development, APScheduler (started in app.py) calls them automatically.
# ============================================================

import time
from datetime import datetime, timezone
from flask import Blueprint, request

from services import gmail_service, groq_service, supabase_service as db
from services.event_engine import process_groq_result
from services import notification_service as notif
from utils.helpers import success, error, require_cron_secret, now_unix, unix_24h_ago

cron_bp = Blueprint("cron", __name__)


@cron_bp.route("/poll-emails", methods=["POST", "GET"])
@require_cron_secret
def poll_emails():
    """
    Main email processing pipeline:
      1. Get timestamp of last successful poll from DB
      2. Fetch new emails from Gmail since that timestamp
      3. For each unseen email:
         a. Skip if already processed
         b. Trim/clean the body
         c. Send to Groq for AI extraction
         d. Run event engine to insert/update DB
      4. Save new timestamp to DB
      5. Log run stats to cron_logs table

    Returns a summary of what happened.
    """
    start_time = time.time()
    ran_at     = datetime.now(timezone.utc).isoformat()

    emails_found = 0
    processed    = 0
    skipped      = 0
    skip_reasons = {}
    run_error    = None

    try:
        # Step 1: Get the timestamp we last successfully polled
        stored_ts = db.get_config_value("last_email_poll_timestamp")
        after_ts  = int(stored_ts) if stored_ts else unix_24h_ago()

        # Step 2: Fetch new emails from Gmail
        emails = gmail_service.fetch_recent_emails(after_timestamp=after_ts)
        emails_found = len(emails)

        # Step 3: Process each email
        for email in emails:
            email_id = email["id"]
            subject  = email["subject"]
            body     = email["body"]

            # Skip already-processed emails (deduplication)
            if db.is_email_processed(email_id):
                skipped += 1
                skip_reasons["already_processed"] = skip_reasons.get("already_processed", 0) + 1
                continue

            # Clean up email body (strip quotes, signatures)
            clean_body = gmail_service.trim_email_body(body)

            # Send to Groq for AI analysis
            result = groq_service.parse_email_with_groq(subject, clean_body)

            if not result:
                skipped += 1
                skip_reasons["groq_failed"] = skip_reasons.get("groq_failed", 0) + 1
                db.mark_email_processed(email_id, subject)
                continue

            if not result.get("relevant"):
                skipped += 1
                skip_reasons["not_relevant"] = skip_reasons.get("not_relevant", 0) + 1
                db.mark_email_processed(email_id, subject)
                continue

            # Process the AI result — insert/update event in DB
            status = process_groq_result(result, email_id)
            db.mark_email_processed(email_id, subject)
            processed += 1
            print(f"[CRON] Email {email_id[:8]}... → {status}")

        # Step 4: Save current timestamp so next run starts from here
        db.set_config_value("last_email_poll_timestamp", str(now_unix()))

    except Exception as e:
        run_error = str(e)
        print(f"[CRON] Poll error: {e}")

    # Step 5: Log the run
    duration_ms = int((time.time() - start_time) * 1000)
    db.insert_cron_log({
        "ran_at":        ran_at,
        "emails_found":  emails_found,
        "processed":     processed,
        "skipped":       skipped,
        "skip_reasons":  skip_reasons,
        "duration_ms":   duration_ms,
        "error":         run_error,
    })

    summary = {
        "emails_found": emails_found,
        "processed":    processed,
        "skipped":      skipped,
        "skip_reasons": skip_reasons,
        "duration_ms":  duration_ms,
        "error":        run_error,
    }

    if run_error:
        return error("Cron run completed with errors", 500, summary)
    return success(data=summary, message="Cron run complete")


@cron_bp.route("/send-notifications", methods=["POST", "GET"])
@require_cron_secret
def send_due_notifications():
    """
    Check the scheduled_notifications table for any notifications
    whose send_at time has passed and haven't been sent yet.
    Send them via Firebase and mark as sent.
    """
    try:
        due = db.get_due_notifications()
        if not due:
            return success(data={"sent": 0}, message="No notifications due")

        tokens = db.get_device_tokens()
        sent_count = 0

        for notif_row in due:
            result = notif.send_push_notification(
                title=notif_row["title"],
                body=notif_row["body"],
                priority=notif_row["priority"],
                tokens=tokens,
            )
            db.mark_notification_sent(notif_row["id"])
            if result["success"] > 0:
                sent_count += 1

        return success(data={"sent": sent_count, "total_due": len(due)})
    except Exception as e:
        return error("Failed to send notifications", 500, e)
