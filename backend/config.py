# ============================================================
# config.py
# Loads all environment variables in ONE place.
# Every other file imports from here — never from os.environ directly.
# This makes it easy to see all config at a glance.
# ============================================================

import os
from dotenv import load_dotenv

# Load the .env file into os.environ
load_dotenv()

class Config:
    # --- Flask ---
    SECRET_KEY       = os.environ.get("FLASK_SECRET_KEY", "fallback-dev-secret")
    ENV              = os.environ.get("FLASK_ENV", "development")
    DEBUG            = ENV == "development"

    # --- Supabase ---
    SUPABASE_URL         = os.environ.get("SUPABASE_URL") or os.environ.get("NEXT_PUBLIC_SUPABASE_URL")
    SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY")
    SUPABASE_ANON_KEY    = os.environ.get("NEXT_PUBLIC_SUPABASE_ANON_KEY")

    # --- Gmail ---
    GMAIL_CLIENT_ID     = os.environ.get("GMAIL_CLIENT_ID")
    GMAIL_CLIENT_SECRET = os.environ.get("GMAIL_CLIENT_SECRET")
    GMAIL_REDIRECT_URI  = os.environ.get("GMAIL_REDIRECT_URI", "http://localhost:5000/api/auth/gmail/callback")
    GMAIL_REFRESH_TOKEN = os.environ.get("GMAIL_REFRESH_TOKEN")

    # --- Groq AI ---
    GROQ_API_KEY = os.environ.get("GROQ_API_KEY")

    # --- Firebase ---
    FIREBASE_PROJECT_ID   = os.environ.get("FIREBASE_PROJECT_ID")
    FIREBASE_CLIENT_EMAIL = os.environ.get("FIREBASE_CLIENT_EMAIL")
    FIREBASE_PRIVATE_KEY  = os.environ.get("FIREBASE_PRIVATE_KEY", "").replace("\\n", "\n")

    # --- Security ---
    CRON_SECRET = os.environ.get("CRON_SECRET")

    @classmethod
    def validate(cls):
        """
        Call this on startup to warn about missing critical variables.
        Helps you catch config mistakes early.
        """
        required = {
            "SUPABASE_URL":         cls.SUPABASE_URL,
            "SUPABASE_SERVICE_KEY": cls.SUPABASE_SERVICE_KEY,
            "GROQ_API_KEY":         cls.GROQ_API_KEY,
            "CRON_SECRET":          cls.CRON_SECRET,
        }
        missing = [k for k, v in required.items() if not v]
        if missing:
            print(f"[CONFIG WARNING] Missing environment variables: {', '.join(missing)}")
        else:
            print("[CONFIG] All required environment variables are loaded.")
