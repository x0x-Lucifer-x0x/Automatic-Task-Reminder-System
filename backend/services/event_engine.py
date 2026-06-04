# ============================================================
# services/event_engine.py
# The brain of the system.
# Takes a Groq AI result and decides what to do:
#   - Insert a new event
#   - Update an existing event (if something changed)
#   - Log no-change quietly
#   - Send push notifications when needed
# ============================================================

import json
from datetime import datetime, timezone
from services import supabase_service as db
from services import notification_service as notif

# Fields we track for change detection (diff computation)
TRACKED_FIELDS = [
    "title", "event_date", "event_time", "location", "mode",
    "compulsory", "priority", "shortlisted", "eligible",
    "company_name", "company_role", "company_ctc", "company_deadline",
    "requirements", "warnings", "checklist", "notes",
]


def process_groq_result(result: dict, email_id: str) -> str:
    """
    Main entry point. Takes a validated Groq result and email_id.
    Returns a status string describing what happened.

    Flow:
      1. Ignore if not relevant
      2. Log and skip irrelevant_update without touching the events table
      3. Fetch existing event from DB
      4. Insert new event if none exists
      5. Skip if no_change
      6. Compute diff for minor/major updates
      7. Apply diff + send notifications for major updates
    """
    if not result.get("relevant") or not result.get("event_key"):
        return "skipped:not_relevant"

    event_key   = result["event_key"]
    update_type = result.get("update_type", "no_change")

    # --- IRRELEVANT UPDATE: just log it, don't touch events table ---
    if update_type == "irrelevant_update":
        _log_event_update(event_key, "irrelevant_update", email_id, {})
        return "logged:irrelevant_update"

    # --- Fetch existing event from DB ---
    existing = db.get_event_by_key(event_key)
    incoming = _build_event_row(result)

    # --- NEW EVENT: insert and notify ---
    if not existing:
        db.upsert_event({**incoming, "last_email_id": email_id})
        _log_event_update(event_key, "new_event", email_id, incoming)

        # Get device tokens for push notification
        tokens = db.get_device_tokens()
        notif.send_event_notification(
            title=f"New: {result['event']['title']}",
            checklist=result.get("checklist", []),
            priority=result.get("priority", "medium"),
            tokens=tokens,
        )

        # Schedule pre-event reminders
        if result["event"].get("date"):
            db.schedule_notifications(
                event_key=event_key,
                event_title=result["event"]["title"],
                event_date=result["event"]["date"],
                event_time=result["event"].get("time", ""),
                checklist=result.get("checklist", []),
                priority=result.get("priority", "medium"),
            )

        return "inserted:new_event"

    # --- NO CHANGE: just log quietly ---
    if update_type == "no_change":
        _log_event_update(event_key, "no_change", email_id, {})
        return "logged:no_change"

    # --- MINOR or MAJOR UPDATE: compute what changed ---
    diff = _compute_diff(existing, incoming)

    # If diff is empty despite the AI claiming an update, treat as no_change
    if not diff:
        _log_event_update(event_key, "no_change", email_id, {})
        return "logged:no_change_empty_diff"

    # Apply the changed fields to the DB
    db.update_event(event_key, {
        **diff,
        "updated_at":    datetime.now(timezone.utc).isoformat(),
        "last_email_id": email_id,
    })
    _log_event_update(event_key, update_type, email_id, diff)

    # Only notify for major updates (minor = silent DB update)
    if update_type == "major_update":
        changed_fields = ", ".join(diff.keys())
        tokens = db.get_device_tokens()
        notif.send_push_notification(
            title=f"Updated: {result['event']['title']}",
            body=f"Changed: {changed_fields}",
            priority=result.get("priority", "medium"),
            tokens=tokens,
        )
        # Reschedule reminders with new date/time
        if result["event"].get("date"):
            db.schedule_notifications(
                event_key=event_key,
                event_title=result["event"]["title"],
                event_date=result["event"]["date"],
                event_time=result["event"].get("time", ""),
                checklist=result.get("checklist", []),
                priority=result.get("priority", "medium"),
            )

    return f"updated:{update_type}"


def _build_event_row(r: dict) -> dict:
    """
    Flatten the nested Groq result into a flat dict
    matching the Supabase 'events' table schema.
    """
    return {
        "event_key":        r["event_key"],
        "title":            r["event"]["title"],
        "event_date":       r["event"]["date"]     or None,
        "event_time":       r["event"]["time"]     or None,
        "location":         r["event"]["location"] or None,
        "mode":             r["event"]["mode"],
        "compulsory":       r["event"]["compulsory"],
        "priority":         r["priority"],
        "shortlisted":      r["shortlisted"],
        "eligible":         r["eligible"],
        "company_name":     r["company"]["name"]        or None,
        "company_role":     r["company"]["role"]        or None,
        "company_ctc":      r["company"]["stipend_ctc"] or None,
        "company_deadline": r["company"]["deadline"]    or None,
        "requirements":     r["requirements"],
        "warnings":         r["warnings"],
        "checklist":        r["checklist"],
        "notes":            r["notes"] or None,
    }


def _compute_diff(existing: dict, incoming: dict) -> dict:
    """
    Compare the existing DB row with the incoming data.
    Return only the fields that have actually changed.
    Uses JSON serialization to handle list comparison correctly.
    """
    diff = {}
    for field in TRACKED_FIELDS:
        old_val = existing.get(field)
        new_val = incoming.get(field)
        if json.dumps(old_val, sort_keys=True) != json.dumps(new_val, sort_keys=True):
            diff[field] = new_val
    return diff


def _log_event_update(event_key: str, update_type: str, email_id: str, diff: dict) -> None:
    """Write a record to event_updates for audit trail / debugging."""
    from services.supabase_service import _client
    _client.table("event_updates").insert({
        "event_key":   event_key,
        "update_type": update_type,
        "email_id":    email_id,
        "diff":        diff,
    }).execute()
