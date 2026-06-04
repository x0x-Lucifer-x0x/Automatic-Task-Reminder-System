# ============================================================
# services/supabase_service.py
# All database operations using the Supabase Python SDK.
# Think of this as your "database layer" — routes call these
# functions, never Supabase directly.
# ============================================================

from supabase import create_client, Client
from config import Config

# Create one Supabase client at module load time.
# Uses the SERVICE KEY (full access) — only safe on the backend.
_client: Client = create_client(Config.SUPABASE_URL, Config.SUPABASE_SERVICE_KEY)


# ──────────────────────────────────────────────
# EVENTS
# ──────────────────────────────────────────────

def get_all_events() -> list:
    """Fetch all events ordered by date (soonest first, nulls last)."""
    response = (
        _client.table("events")
        .select("*")
        .order("event_date", desc=False)
        .execute()
    )
    return response.data or []


def get_event_by_key(event_key: str) -> dict | None:
    """Fetch a single event by its unique event_key slug."""
    response = (
        _client.table("events")
        .select("*")
        .eq("event_key", event_key)
        .single()
        .execute()
    )
    return response.data


def upsert_event(event_data: dict) -> dict:
    """
    Insert a new event OR update an existing one.
    Supabase upsert matches on event_key (set as unique in DB).
    """
    response = (
        _client.table("events")
        .upsert(event_data, on_conflict="event_key")
        .execute()
    )
    return response.data[0] if response.data else {}


def update_event(event_key: str, fields: dict) -> dict:
    """Update specific fields of an existing event."""
    response = (
        _client.table("events")
        .update(fields)
        .eq("event_key", event_key)
        .execute()
    )
    return response.data[0] if response.data else {}


def delete_event(event_key: str) -> bool:
    """Delete an event. Returns True if successful."""
    response = (
        _client.table("events")
        .delete()
        .eq("event_key", event_key)
        .execute()
    )
    return True


# ──────────────────────────────────────────────
# PROCESSED EMAILS (deduplication table)
# ──────────────────────────────────────────────

def is_email_processed(email_id: str) -> bool:
    """Check if we've already handled this Gmail message ID."""
    response = (
        _client.table("processed_emails")
        .select("id")
        .eq("email_id", email_id)
        .execute()
    )
    return len(response.data) > 0


def mark_email_processed(email_id: str, subject: str = "") -> None:
    """Record that we've processed this email so we skip it next time."""
    _client.table("processed_emails").insert({
        "email_id": email_id,
        "subject":  subject,
    }).execute()


# ──────────────────────────────────────────────
# APP CONFIG (key-value store in DB)
# ──────────────────────────────────────────────

def get_config_value(key: str) -> str | None:
    """Read a config value from the app_config table."""
    response = (
        _client.table("app_config")
        .select("value")
        .eq("key", key)
        .single()
        .execute()
    )
    return response.data.get("value") if response.data else None


def set_config_value(key: str, value: str) -> None:
    """Write/update a config value (upsert on key)."""
    _client.table("app_config").upsert(
        {"key": key, "value": value},
        on_conflict="key"
    ).execute()


# ──────────────────────────────────────────────
# CRON LOGS
# ──────────────────────────────────────────────

def insert_cron_log(log: dict) -> None:
    """Save a record of each cron run for the admin dashboard."""
    _client.table("cron_logs").insert(log).execute()


def get_cron_logs(limit: int = 20) -> list:
    """Fetch the most recent cron run logs."""
    response = (
        _client.table("cron_logs")
        .select("*")
        .order("ran_at", desc=True)
        .limit(limit)
        .execute()
    )
    return response.data or []


# ──────────────────────────────────────────────
# ADMIN STATS
# ──────────────────────────────────────────────

def get_admin_stats() -> dict:
    """Compute summary counts for the admin dashboard."""
    events_resp = _client.table("events").select("priority, shortlisted").execute()
    events = events_resp.data or []

    emails_resp = (
        _client.table("processed_emails")
        .select("id", count="exact")
        .execute()
    )

    return {
        "total_events":     len(events),
        "high_priority":    sum(1 for e in events if e.get("priority") == "high"),
        "shortlisted":      sum(1 for e in events if e.get("shortlisted") == "true"),
        "processed_emails": emails_resp.count or 0,
    }


# ──────────────────────────────────────────────
# SCHEDULED NOTIFICATIONS
# ──────────────────────────────────────────────

def get_due_notifications() -> list:
    """Return all unsent notifications whose send_at time has passed."""
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).isoformat()
    response = (
        _client.table("scheduled_notifications")
        .select("*")
        .eq("sent", False)
        .lte("send_at", now)
        .execute()
    )
    return response.data or []


def mark_notification_sent(notif_id: str) -> None:
    """Mark a scheduled notification as sent so it isn't re-sent."""
    _client.table("scheduled_notifications").update({"sent": True}).eq("id", notif_id).execute()


def schedule_notifications(event_key: str, event_title: str,
                            event_date: str, event_time: str,
                            checklist: list, priority: str) -> None:
    """
    Create pre-event reminder rows in scheduled_notifications.
    The cron job reads these and sends push notifications at the right time.
    """
    from datetime import datetime, timedelta, timezone

    time_str = event_time if event_time and len(event_time) == 5 else "09:00"
    try:
        event_dt = datetime.fromisoformat(f"{event_date}T{time_str}:00").replace(tzinfo=timezone.utc)
    except ValueError:
        return  # Bad date format — skip silently

    now = datetime.now(timezone.utc)

    # Delete any old unsent reminders for this event first
    _client.table("scheduled_notifications").delete()\
        .eq("event_key", event_key).eq("sent", False).execute()

    checklist_preview = " · ".join(checklist[:3]) or "Check event details"

    # Define when to send reminders (offset from event time)
    offsets = [
        ("Night before reminder",       timedelta(hours=-16)),
        ("Morning reminder",            timedelta(hours=-3)),
        ("1 hour before",               timedelta(hours=-1)),
    ]
    if priority == "high":
        offsets += [
            ("30 minutes before",       timedelta(minutes=-30)),
            ("15 minutes before — FINAL", timedelta(minutes=-15)),
        ]

    rows = []
    for label, offset in offsets:
        send_at = event_dt + offset
        if send_at > now:
            rows.append({
                "event_key": event_key,
                "title":     f"{label}: {event_title}",
                "body":      checklist_preview,
                "send_at":   send_at.isoformat(),
                "priority":  priority,
                "sent":      False,
            })

    if rows:
        _client.table("scheduled_notifications").insert(rows).execute()


# ──────────────────────────────────────────────
# DEVICE TOKENS (for push notifications)
# ──────────────────────────────────────────────

def get_device_tokens() -> list:
    """Return all FCM device tokens registered for push notifications."""
    response = _client.table("device_tokens").select("fcm_token").execute()
    return [row["fcm_token"] for row in (response.data or [])]


def register_device_token(fcm_token: str) -> None:
    """Save a new FCM device token (upsert so no duplicates)."""
    _client.table("device_tokens").upsert(
        {"fcm_token": fcm_token},
        on_conflict="fcm_token"
    ).execute()
