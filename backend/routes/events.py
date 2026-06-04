# ============================================================
# routes/events.py
# REST API endpoints for events.
#
# GET  /api/events              → all events (for dashboard)
# GET  /api/events/<event_key>  → single event detail
# PUT  /api/events/<event_key>  → update event fields
# DELETE /api/events/<event_key> → delete event
# ============================================================

from flask import Blueprint, request
from services import supabase_service as db
from utils.helpers import success, error

# Blueprint groups related routes together.
# Prefix /api/events is added in app.py when registering.
events_bp = Blueprint("events", __name__)


@events_bp.route("/", methods=["GET"])
def get_all_events():
    """
    Return all events sorted by date.
    Frontend calls this to render the dashboard.

    Response: { ok: true, data: [ ...events ] }
    """
    try:
        events = db.get_all_events()
        return success(data=events)
    except Exception as e:
        return error("Failed to fetch events", 500, e)


@events_bp.route("/<event_key>", methods=["GET"])
def get_event(event_key):
    """
    Return a single event by its key slug.
    Frontend event-detail.html calls this.

    Response: { ok: true, data: { ...event } }
    """
    try:
        event = db.get_event_by_key(event_key)
        if not event:
            return error(f"Event '{event_key}' not found", 404)
        return success(data=event)
    except Exception as e:
        return error("Failed to fetch event", 500, e)


@events_bp.route("/<event_key>", methods=["PUT"])
def update_event(event_key):
    """
    Update specific fields of an event.
    Useful for manual edits from the admin UI.

    Body: { "priority": "high", "notes": "..." }
    Response: { ok: true, data: { ...updated_event } }
    """
    try:
        fields = request.get_json()
        if not fields:
            return error("Request body must be JSON")

        # Don't allow changing the primary key via this endpoint
        fields.pop("event_key", None)
        fields.pop("id", None)

        updated = db.update_event(event_key, fields)
        if not updated:
            return error(f"Event '{event_key}' not found", 404)
        return success(data=updated, message="Event updated")
    except Exception as e:
        return error("Failed to update event", 500, e)


@events_bp.route("/<event_key>", methods=["DELETE"])
def delete_event(event_key):
    """
    Delete an event permanently.
    Response: { ok: true, message: "Event deleted" }
    """
    try:
        db.delete_event(event_key)
        return success(message="Event deleted")
    except Exception as e:
        return error("Failed to delete event", 500, e)
