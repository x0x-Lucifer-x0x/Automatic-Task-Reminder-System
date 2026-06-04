# ============================================================
# routes/admin.py
# Admin dashboard API endpoints.
#
# GET  /api/admin/stats       → event counts and stats
# GET  /api/admin/logs        → recent cron run history
# GET  /api/admin/gmail-status → is Gmail authorized?
# POST /api/admin/device-token → register FCM push token
# ============================================================

from flask import Blueprint, request
from services import supabase_service as db
from config import Config
from utils.helpers import success, error

admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/stats", methods=["GET"])
def get_stats():
    """
    Return summary statistics for the admin dashboard.
    Response: { ok: true, data: { total_events, high_priority, ... } }
    """
    try:
        stats = db.get_admin_stats()
        return success(data=stats)
    except Exception as e:
        return error("Failed to fetch stats", 500, e)


@admin_bp.route("/logs", methods=["GET"])
def get_logs():
    """
    Return the last 20 cron run logs.
    Response: { ok: true, data: [ ...logs ] }
    """
    try:
        limit = int(request.args.get("limit", 20))
        logs = db.get_cron_logs(limit=limit)
        return success(data=logs)
    except Exception as e:
        return error("Failed to fetch logs", 500, e)


@admin_bp.route("/gmail-status", methods=["GET"])
def gmail_status():
    """
    Check whether a Gmail refresh token is stored (either in .env or DB).
    Frontend uses this to show the 'Authorize Gmail' warning banner.

    Response: { ok: true, data: { authorized: true/false } }
    """
    try:
        # Check .env first, then database
        token = Config.GMAIL_REFRESH_TOKEN
        if not token:
            token = db.get_config_value("gmail_refresh_token")
        return success(data={"authorized": bool(token)})
    except Exception as e:
        return error("Failed to check Gmail status", 500, e)


@admin_bp.route("/device-token", methods=["POST"])
def register_device_token():
    """
    Register a Firebase FCM device token for push notifications.
    The frontend/mobile app sends this after the user grants notification permission.

    Body: { "fcm_token": "device_token_string" }
    Response: { ok: true, message: "Token registered" }
    """
    try:
        data = request.get_json()
        token = data.get("fcm_token") if data else None
        if not token:
            return error("fcm_token is required")
        db.register_device_token(token)
        return success(message="Token registered")
    except Exception as e:
        return error("Failed to register token", 500, e)
