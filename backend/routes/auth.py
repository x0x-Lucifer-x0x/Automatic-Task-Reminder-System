# ============================================================
# routes/auth.py
# Gmail OAuth 2.0 authorization flow.
#
# Step 1: GET  /api/auth/gmail         → redirects user to Google consent
# Step 2: GET  /api/auth/gmail/callback → Google redirects here with code
#                                         → exchanges code for refresh token
#                                         → saves token to DB
#
# After this one-time setup, the refresh token is stored and
# gmail_service.py will use it automatically forever.
# ============================================================

from flask import Blueprint, request, redirect
from services import gmail_service
from services import supabase_service as db
from config import Config
from utils.helpers import success, error

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/gmail", methods=["GET"])
def gmail_authorize():
    """
    Step 1: Check the CRON_SECRET in ?secret= then redirect to Google.
    Only you (the admin) should call this URL once during setup.

    Usage: http://localhost:5000/api/auth/gmail?secret=YOUR_CRON_SECRET
    """
    secret = request.args.get("secret")
    if secret != Config.CRON_SECRET:
        return error("Unauthorized — invalid secret", 401)

    # Build the Google OAuth URL and redirect the browser to it
    oauth_url = gmail_service.get_oauth_url()
    return redirect(oauth_url)


@auth_bp.route("/gmail/callback", methods=["GET"])
def gmail_callback():
    """
    Step 2: Google redirects here after the user grants permission.
    We exchange the one-time 'code' for a long-lived refresh token.
    The refresh token is saved to the DB so it survives server restarts.
    """
    code  = request.args.get("code")
    error_param = request.args.get("error")

    if error_param:
        return error(f"Gmail OAuth denied: {error_param}", 400)

    if not code:
        return error("No authorization code received from Google", 400)

    try:
        refresh_token = gmail_service.exchange_code_for_token(code)

        # Save to DB (persists across server restarts / redeployments)
        db.set_config_value("gmail_refresh_token", refresh_token)

        # Also print to console for manual backup to .env
        print(f"[AUTH] Gmail refresh token obtained. Add to .env:\nGMAIL_REFRESH_TOKEN={refresh_token}")

        return success(message="Gmail authorized successfully! You can close this tab.")
    except Exception as e:
        return error("Failed to exchange code for token", 500, e)
