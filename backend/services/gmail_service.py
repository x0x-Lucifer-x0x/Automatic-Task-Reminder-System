# ============================================================
# services/gmail_service.py
# Handles Gmail OAuth and reading placement emails.
# Uses Google's official Python client library.
# ============================================================

import base64
import re
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from config import Config

# Gmail scopes — read-only is enough (we don't send emails)
SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]

# Keywords that indicate a placement-related email
PLACEMENT_KEYWORDS = [
    "placement", "pat", "shortlist", "shortlisted", "internship",
    "campus", "recruitment", "neopat", "deadline", "aptitude",
    "hiring", "drive", "eligible", "eligibility", "selection",
    "interview", "round", "company",
]

# Subjects/bodies that are definitely NOT placement emails
HARD_IRRELEVANT = [
    "password reset", "verify your email", "one time password",
    "billing receipt", "payment successful", "invoice #",
]


def _get_gmail_service():
    """
    Build and return an authenticated Gmail API client.
    Uses the refresh token stored in config (from .env or DB).
    Auto-refreshes the access token when it expires.
    """
    creds = Credentials(
        token=None,                              # No access token — will be fetched via refresh
        refresh_token=Config.GMAIL_REFRESH_TOKEN,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=Config.GMAIL_CLIENT_ID,
        client_secret=Config.GMAIL_CLIENT_SECRET,
        scopes=SCOPES,
    )

    # If credentials are expired, refresh them automatically
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())

    return build("gmail", "v1", credentials=creds)


def get_oauth_url() -> str:
    """
    Generate the Gmail OAuth consent page URL.
    User visits this URL, grants permission, and Google
    redirects back to GMAIL_REDIRECT_URI with a code.
    """
    from google_auth_oauthlib.flow import Flow
    flow = Flow.from_client_config(
        {
            "web": {
                "client_id":     Config.GMAIL_CLIENT_ID,
                "client_secret": Config.GMAIL_CLIENT_SECRET,
                "redirect_uris": [Config.GMAIL_REDIRECT_URI],
                "auth_uri":      "https://accounts.google.com/o/oauth2/auth",
                "token_uri":     "https://oauth2.googleapis.com/token",
            }
        },
        scopes=SCOPES,
    )
    flow.redirect_uri = Config.GMAIL_REDIRECT_URI
    url, _ = flow.authorization_url(
        access_type="offline",    # Gets a refresh token (long-lived)
        prompt="consent",         # Force consent screen to always get refresh token
    )
    return url


def exchange_code_for_token(code: str) -> str:
    """
    Exchange the OAuth callback code for a refresh token.
    Call this once during setup; store the refresh token in .env.
    """
    from google_auth_oauthlib.flow import Flow
    flow = Flow.from_client_config(
        {
            "web": {
                "client_id":     Config.GMAIL_CLIENT_ID,
                "client_secret": Config.GMAIL_CLIENT_SECRET,
                "redirect_uris": [Config.GMAIL_REDIRECT_URI],
                "auth_uri":      "https://accounts.google.com/o/oauth2/auth",
                "token_uri":     "https://oauth2.googleapis.com/token",
            }
        },
        scopes=SCOPES,
    )
    flow.redirect_uri = Config.GMAIL_REDIRECT_URI
    flow.fetch_token(code=code)
    return flow.credentials.refresh_token


def fetch_recent_emails(after_timestamp: int, max_results: int = 20) -> list:
    """
    Fetch placement-related emails received after `after_timestamp` (Unix seconds).
    Returns a list of dicts with: id, subject, sender, body.

    Args:
        after_timestamp: Only fetch emails newer than this Unix timestamp.
        max_results:     Maximum number of emails to return.
    """
    service = _get_gmail_service()

    # Gmail search query — same as typing in the Gmail search bar
    query = f"after:{after_timestamp}"

    result = service.users().messages().list(
        userId="me",
        q=query,
        maxResults=max_results,
    ).execute()

    messages = result.get("messages", [])
    emails = []

    for msg_ref in messages:
        msg = service.users().messages().get(
            userId="me",
            id=msg_ref["id"],
            format="full",
        ).execute()

        subject = _get_header(msg, "subject")
        sender  = _get_header(msg, "from")
        body    = _extract_body(msg.get("payload", {}))

        # Skip emails that are clearly not placement-related
        if not _is_relevant(subject, body):
            continue

        emails.append({
            "id":      msg["id"],
            "subject": subject,
            "sender":  sender,
            "body":    body,
        })

    return emails


def _get_header(message: dict, name: str) -> str:
    """Extract a header value (e.g. 'subject', 'from') from a Gmail message."""
    headers = message.get("payload", {}).get("headers", [])
    for h in headers:
        if h["name"].lower() == name.lower():
            return h["value"]
    return ""


def _extract_body(payload: dict) -> str:
    """
    Recursively extract plain text from a Gmail message payload.
    Gmail messages can be nested MIME parts; we prefer text/plain.
    """
    if not payload:
        return ""

    # Direct body data
    if payload.get("body", {}).get("data"):
        raw = payload["body"]["data"]
        return base64.urlsafe_b64decode(raw + "==").decode("utf-8", errors="ignore")

    # Multi-part — look for text/plain first, then text/html
    parts = payload.get("parts", [])
    for mime_type in ("text/plain", "text/html"):
        for part in parts:
            if part.get("mimeType") == mime_type and part.get("body", {}).get("data"):
                raw = part["body"]["data"]
                text = base64.urlsafe_b64decode(raw + "==").decode("utf-8", errors="ignore")
                if mime_type == "text/html":
                    # Strip HTML tags for plain text
                    text = re.sub(r"<[^>]+>", " ", text)
                    text = re.sub(r"\s+", " ", text).strip()
                return text

    # Recurse into nested parts
    for part in parts:
        text = _extract_body(part)
        if text:
            return text

    return ""


def _is_relevant(subject: str, body: str) -> bool:
    """
    Quick filter: return False for emails that are definitely not placement-related.
    This saves Groq API calls for obvious spam/system emails.
    """
    if not body or len(body.strip()) < 20:
        return False

    combined = f"{subject} {body[:300]}".lower()

    # Block definitive non-placement content
    if any(kw in combined for kw in HARD_IRRELEVANT):
        return False

    return True  # Pass everything else to Groq for accurate classification


def trim_email_body(body: str) -> str:
    """
    Remove email thread quotes and signatures to reduce token usage.
    Keeps only the latest part of a reply chain.
    """
    lines = body.split("\n")
    cleaned = []
    in_quote = False

    for line in lines:
        stripped = line.strip()
        # Common quote header patterns
        if re.match(r"^On .+wrote:$", stripped, re.IGNORECASE):
            in_quote = True
            continue
        if stripped.startswith(">"):
            in_quote = True
            continue
        if in_quote and stripped == "":
            in_quote = False
            continue
        if not in_quote:
            cleaned.append(line)

    # Also cut at common signature markers
    result = "\n".join(cleaned)
    for marker in ["--\n", "___", "Thanks,", "Regards,", "Best regards,",
                   "DISCLAIMER:", "CONFIDENTIALITY NOTICE"]:
        idx = result.find(marker)
        if idx > 100:  # Keep at least 100 chars before cutting
            result = result[:idx]
            break

    return result.strip()
