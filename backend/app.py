# ============================================================
# app.py
# Flask application entry point.
# This is the file you run to start the server: python app.py
#
# What this file does:
#   1. Creates the Flask app
#   2. Configures CORS so the frontend HTML file can call our APIs
#   3. Registers all route blueprints under /api/...
#   4. Starts a background scheduler to run cron jobs automatically
#   5. Starts the Flask dev server
# ============================================================

from flask import Flask, jsonify
from flask_cors import CORS
from apscheduler.schedulers.background import BackgroundScheduler
import requests

from config import Config
from routes.events import events_bp
from routes.admin  import admin_bp
from routes.auth   import auth_bp
from routes.cron   import cron_bp


def create_app() -> Flask:
    """
    Application factory function.
    Creates and configures the Flask app.
    Using a factory makes it easier to test and extend.
    """
    app = Flask(__name__)
    app.secret_key = Config.SECRET_KEY
 
    # ── CORS Configuration ─────────────────────────────────
    # CORS = Cross-Origin Resource Sharing.
    # Without this, browsers block requests from frontend (file://)
    # to backend (http://localhost:5000).
    #
    # In development: allow all origins.
    # In production: replace "*" with your actual frontend domain.
    CORS(app, resources={
        r"/api/*": {
            "origins": "*",   # TODO: change to "https://yourdomain.com" in production
            "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
            "allow_headers": ["Content-Type", "Authorization"],
        }
    })

    # ── Register Route Blueprints ───────────────────────────
    # Each blueprint handles a group of related endpoints.
    # The url_prefix means all routes in events_bp start with /api/events, etc.
    app.register_blueprint(events_bp, url_prefix="/api/events")
    app.register_blueprint(admin_bp,  url_prefix="/api/admin")
    app.register_blueprint(auth_bp,   url_prefix="/api/auth")
    app.register_blueprint(cron_bp,   url_prefix="/api/cron")

    # ── Health Check ────────────────────────────────────────
    @app.route("/api/health")
    def health():
        """Simple ping endpoint. Useful for monitoring."""
        return jsonify({"ok": True, "message": "PlacementOS backend is running"})

    # ── Global Error Handlers ───────────────────────────────
    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"ok": False, "error": "Endpoint not found"}), 404

    @app.errorhandler(405)
    def method_not_allowed(e):
        return jsonify({"ok": False, "error": "Method not allowed"}), 405

    @app.errorhandler(500)
    def internal_error(e):
        return jsonify({"ok": False, "error": "Internal server error", "details": str(e)}), 500

    return app


def start_scheduler(app: Flask) -> None:
    """
    Start a background scheduler to run cron jobs automatically.
    This replaces Vercel's cron configuration from the original project.

    Jobs:
      - poll_emails:          every 5 minutes
      - send_notifications:   every 1 minute
    """
    scheduler = BackgroundScheduler()

    def _call_cron(path: str):
        """Call our own cron endpoint internally using the CRON_SECRET."""
        try:
            url = f"http://localhost:5000/api/cron/{path}?secret={Config.CRON_SECRET}"
            resp = requests.post(url, timeout=60)
            print(f"[SCHEDULER] {path} → {resp.status_code}")
        except Exception as e:
            print(f"[SCHEDULER] {path} failed: {e}")

    # Poll Gmail every 5 minutes
    scheduler.add_job(
        func=lambda: _call_cron("poll-emails"),
        trigger="interval",
        minutes=5,
        id="poll_emails",
    )

    # Send due notifications every 1 minute
    scheduler.add_job(
        func=lambda: _call_cron("send-notifications"),
        trigger="interval",
        minutes=1,
        id="send_notifications",
    )

    scheduler.start()
    print("[SCHEDULER] Background jobs started (poll: 5min, notifications: 1min)")


# ── Application Entry Point ──────────────────────────────────
if __name__ == "__main__":
    # Validate required environment variables on startup
    Config.validate()

    # Create the Flask app
    app = create_app()

    # Start background cron scheduler (only in development)
    # In production, use an external cron service to call /api/cron/poll-emails
    if Config.ENV == "development":
        start_scheduler(app)

    print("\n PlacementOS backend running at http://localhost:5000")
    print(" API docs: see README.md for all endpoints\n")

    # Run the Flask development server
    # debug=True enables auto-reload when you save a file
    # use_reloader=False prevents the scheduler from starting twice
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=Config.DEBUG,
        use_reloader=False,   # Important: prevents double-start with APScheduler
    )
