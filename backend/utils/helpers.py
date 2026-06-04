# ============================================================
# utils/helpers.py
# Reusable utilities used across multiple route files.
# ============================================================

import time
from functools import wraps
from flask import request, jsonify
from config import Config


# ──────────────────────────────────────────────
# RESPONSE HELPERS
# Ensures every API response has the same shape.
# Makes it easy to handle on the frontend.
# ──────────────────────────────────────────────

def success(data=None, message="OK", status=200):
    """Standard success response: { ok: true, data: ..., message: ... }"""
    return jsonify({"ok": True, "message": message, "data": data}), status


def error(message="Something went wrong", status=400, details=None):
    """Standard error response: { ok: false, error: ..., details: ... }"""
    body = {"ok": False, "error": message}
    if details:
        body["details"] = str(details)
    return jsonify(body), status


# ──────────────────────────────────────────────
# CRON AUTH DECORATOR
# Protects cron endpoints from unauthorized calls.
# Checks for CRON_SECRET in Authorization header or ?secret= query param.
# Usage:  @require_cron_secret  above a route function
# ──────────────────────────────────────────────

def require_cron_secret(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        expected = Config.CRON_SECRET
        if not expected:
            return error("CRON_SECRET not configured on server", 500)

        # Check Authorization: Bearer <secret>
        auth_header = request.headers.get("Authorization", "")
        bearer = auth_header.replace("Bearer ", "").strip()

        # Or check ?secret=<secret>
        query_secret = request.args.get("secret", "")

        if bearer != expected and query_secret != expected:
            return error("Unauthorized — invalid cron secret", 401)

        return f(*args, **kwargs)
    return decorated


# ──────────────────────────────────────────────
# TIMESTAMP HELPERS
# ──────────────────────────────────────────────

def now_unix() -> int:
    """Current time as a Unix timestamp (seconds)."""
    return int(time.time())


def unix_24h_ago() -> int:
    """Unix timestamp for 24 hours ago (used as default email poll start)."""
    return int(time.time()) - 86400
