# ============================================================
# services/notification_service.py
# Sends Firebase Cloud Messaging (FCM) push notifications
# to registered Android/iOS devices.
# ============================================================

import firebase_admin
from firebase_admin import credentials, messaging
from config import Config

# Initialize Firebase once (guard prevents duplicate initialization)
if not firebase_admin._apps:
    cert = {
        "type":                        "service_account",
        "project_id":                  Config.FIREBASE_PROJECT_ID,
        "client_email":                Config.FIREBASE_CLIENT_EMAIL,
        "private_key":                 Config.FIREBASE_PRIVATE_KEY,
        "token_uri":                   "https://oauth2.googleapis.com/token",
        # The fields below are required by the SDK but can be empty for basic usage
        "private_key_id":              "",
        "client_id":                   "",
        "auth_uri":                    "https://accounts.google.com/o/oauth2/auth",
        "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
        "client_x509_cert_url":        "",
    }
    cred = credentials.Certificate(cert)
    firebase_admin.initialize_app(cred)


def send_push_notification(title: str, body: str, priority: str, tokens: list) -> dict:
    """
    Send a push notification to a list of FCM device tokens.

    Args:
        title:    Notification title (e.g. "New: Amazon SDE Drive")
        body:     Notification body (e.g. "Carry laptop · Reach early")
        priority: "high", "medium", or "low" — affects Android channel
        tokens:   List of FCM token strings from device_tokens table

    Returns:
        Dict with success/failure counts.
    """
    if not tokens:
        print("[FCM] No device tokens registered — skipping push.")
        return {"success": 0, "failure": 0}

    android_priority  = "high" if priority == "high" else "normal"
    channel_id        = "placement_urgent" if priority == "high" else "placement_general"
    notif_priority    = "max" if priority == "high" else "default"

    message = messaging.MulticastMessage(
        tokens=tokens,
        notification=messaging.Notification(title=title, body=body),
        android=messaging.AndroidConfig(
            priority=android_priority,
            notification=messaging.AndroidNotification(
                channel_id=channel_id,
                priority=notif_priority,
                sound="default",
            ),
        ),
        apns=messaging.APNSConfig(
            payload=messaging.APNSPayload(
                aps=messaging.Aps(
                    alert=messaging.ApsAlert(title=title, body=body),
                    sound="default",
                    badge=1,
                )
            )
        ),
    )

    try:
        response = messaging.send_each_for_multicast(message)
        print(f"[FCM] Sent: {response.success_count} success, {response.failure_count} failure")
        return {
            "success": response.success_count,
            "failure": response.failure_count,
        }
    except Exception as e:
        print(f"[FCM] Error sending push: {e}")
        return {"success": 0, "failure": len(tokens)}


def send_event_notification(title: str, checklist: list, priority: str, tokens: list) -> dict:
    """
    Convenience wrapper that formats the notification body from a checklist.
    Used when a new event is created or a major update occurs.
    """
    body = " · ".join(checklist[:2]) if checklist else "Check event details"
    return send_push_notification(title, body, priority, tokens)
