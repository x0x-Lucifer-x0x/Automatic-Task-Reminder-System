# ============================================================
# services/groq_service.py
# Sends placement emails to Groq (Llama 3) for AI extraction.
# Returns structured event data as a Python dict.
# ============================================================

import json
import time
from groq import Groq
from config import Config

# One Groq client shared across all calls
_client = Groq(api_key=Config.GROQ_API_KEY)

# ──────────────────────────────────────────────
# SYSTEM PROMPT
# Tells the AI exactly what student it is helping
# and what JSON structure to return.
# ──────────────────────────────────────────────
SYSTEM_PROMPT = """
You are a placement email assistant. Extract structured, actionable insights from college placement (PAT) emails.

## STUDENT
Name: Meet Vachhani
ID: 22MIM10069
NeoPat ID: C6O4V2D0
Course: Integrated M.Tech AI (AIML / AI/ML equivalent)

## GOALS
From each email:
- Check relevance (placement, PAT, hiring, tests, deadlines)
- Detect shortlist status (ID > name priority)
- Check eligibility (based on course)
- Extract event + company details
- Identify updates (new / minor / major / no_change)
- Extract requirements, warnings, deadlines
- Generate actionable checklist

## RULES
- If not placement-related → { "relevant": false }
- Normalize event_key (lowercase, underscore, no spaces)
- Same event across emails → same key
- Focus on latest info in threads
- Do not duplicate checklist items
- Prefer ID match over name match

## UPDATE TYPES
new_event | no_change | minor_update | major_update | irrelevant_update

## PRIORITY
high   = shortlisted OR has deadline OR mandatory attendance
medium = useful information
low    = informational only

## OUTPUT — RETURN STRICT JSON ONLY, NO OTHER TEXT
{
  "relevant": true,
  "event_key": "",
  "update_type": "",
  "shortlisted": "true/false/unknown",
  "eligible": "true/false/unknown",
  "event": {
    "title": "",
    "date": "YYYY-MM-DD or empty",
    "time": "HH:MM or empty",
    "location": "",
    "mode": "online/offline/unknown",
    "compulsory": true
  },
  "company": {
    "name": "",
    "role": "",
    "location": "",
    "stipend_ctc": "",
    "deadline": "YYYY-MM-DD or empty"
  },
  "requirements": [],
  "warnings": [],
  "checklist": [],
  "priority": "high/medium/low",
  "notes": ""
}

Return ONLY valid JSON. No markdown, no explanation.
"""


def parse_email_with_groq(subject: str, body: str, extra_content: str = "") -> dict | None:
    """
    Send an email to Groq for AI analysis.
    Returns a structured dict, or None if parsing fails.

    Args:
        subject:       Email subject line
        body:          Email body text (trimmed to 2000 chars)
        extra_content: Optional — content from linked Google Sheets or Excel files
    """

    # Trim input to stay within token limits
    capped_body  = body[:2000]
    capped_extra = extra_content[:1000] if extra_content else None

    # Build the user message
    parts = [f"Subject: {subject}", f"Body:\n{capped_body}"]
    if capped_extra:
        parts.append(f"Extra content:\n{capped_extra}")
    user_message = "\n\n---\n\n".join(parts)

    # Try up to 3 times with exponential backoff (handles rate limits)
    for attempt in range(3):
        try:
            response = _client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user",   "content": user_message},
                ],
                temperature=0.1,        # Low = more deterministic JSON
                max_tokens=600,
                response_format={"type": "json_object"},  # Force JSON output
            )

            raw = response.choices[0].message.content
            parsed = json.loads(raw)
            return _validate_result(parsed)

        except json.JSONDecodeError as e:
            print(f"[GROQ] JSON parse error (attempt {attempt+1}): {e}")
        except Exception as e:
            error_str = str(e)
            print(f"[GROQ] API error (attempt {attempt+1}): {error_str}")

            # Only retry on rate limit (429) or server errors (5xx)
            if "429" in error_str or "500" in error_str or "503" in error_str:
                wait = min(2 ** attempt, 8)   # 1s, 2s, 4s max
                print(f"[GROQ] Retrying in {wait}s...")
                time.sleep(wait)
            else:
                break  # Non-retryable error — give up

    return None


def _validate_result(obj: dict) -> dict:
    """
    Sanitize and fill defaults for the AI response.
    Prevents KeyErrors downstream if the AI omits a field.
    """
    return {
        "relevant":    obj.get("relevant", False),
        "event_key":   _clean_key(obj.get("event_key", "")),
        "update_type": obj.get("update_type", "no_change"),
        "shortlisted": obj.get("shortlisted", "unknown"),
        "eligible":    obj.get("eligible", "unknown"),
        "event": {
            "title":      obj.get("event", {}).get("title", ""),
            "date":       obj.get("event", {}).get("date", ""),
            "time":       obj.get("event", {}).get("time", ""),
            "location":   obj.get("event", {}).get("location", ""),
            "mode":       obj.get("event", {}).get("mode", "unknown"),
            "compulsory": obj.get("event", {}).get("compulsory", True),
        },
        "company": {
            "name":        obj.get("company", {}).get("name", ""),
            "role":        obj.get("company", {}).get("role", ""),
            "location":    obj.get("company", {}).get("location", ""),
            "stipend_ctc": obj.get("company", {}).get("stipend_ctc", ""),
            "deadline":    obj.get("company", {}).get("deadline", ""),
        },
        "requirements": obj.get("requirements", []) if isinstance(obj.get("requirements"), list) else [],
        "warnings":     obj.get("warnings", [])     if isinstance(obj.get("warnings"), list)     else [],
        "checklist":    obj.get("checklist", [])    if isinstance(obj.get("checklist"), list)    else [],
        "priority":     obj.get("priority", "medium"),
        "notes":        obj.get("notes", ""),
    }


def _clean_key(key: str) -> str:
    """Convert any string to a safe lowercase_underscore key."""
    import re
    return re.sub(r"[^a-z0-9_]", "", key.lower().replace(" ", "_"))
