# PlacementOS — API Reference

All responses follow a consistent envelope format:

```json
{ "ok": true,  "data": {...},  "message": "OK" }
{ "ok": false, "error": "...", "details": "..." }
```

Base URL (local development): `http://localhost:5000/api`

---

## Events

### `GET /api/events/`

Returns all events, used to populate the dashboard.

**Response `data`:** Array of event objects, sorted by deadline.

---

### `GET /api/events/<event_key>`

Returns a single event by its slug key.

**Path param:** `event_key` — e.g. `amazon_sde_drive`

**Response `data`:** Single event object.

---

### `PUT /api/events/<event_key>`

Updates fields on an existing event.

**Path param:** `event_key`

**Request body (any subset):**
```json
{
  "priority": "high",
  "notes": "Confirmed shortlisted",
  "status": "active"
}
```

---

### `DELETE /api/events/<event_key>`

Deletes an event permanently.

**Path param:** `event_key`

---

## Admin

### `GET /api/admin/stats`

Returns aggregate counts — total events, emails processed, events by status.

---

### `GET /api/admin/logs`

Returns the last 20 cron run logs (timestamp, emails found, events inserted/updated).

---

### `GET /api/admin/gmail-status`

Returns whether Gmail OAuth is currently authorized.

**Response `data`:**
```json
{ "authorized": true, "email": "you@gmail.com" }
```

---

### `POST /api/admin/device-token`

Registers a Firebase Cloud Messaging (FCM) push token for a device.

**Request body:**
```json
{ "token": "FCM_DEVICE_TOKEN" }
```

---

## Auth

### `GET /api/auth/gmail`

Redirects to Gmail OAuth consent screen.

**Required query param:** `secret=YOUR_CRON_SECRET`

---

### `GET /api/auth/gmail/callback`

OAuth callback URL. Saves the refresh token to the database automatically.
This endpoint is called by Google — you don't call it directly.

---

## Cron (Protected)

All cron endpoints require:
```
Authorization: Bearer YOUR_CRON_SECRET
```

### `POST /api/cron/poll-emails`

Fetches new Gmail messages, runs Groq extraction, and updates the database.

**What it does:**
1. Fetches emails since last poll timestamp via Gmail API
2. Sends each email to Groq (Llama 3) for structured extraction
3. Compares extracted data with existing DB records via `event_engine.py`
4. Inserts new events, updates changed ones, logs everything

---

### `POST /api/cron/send-notifications`

Sends Firebase push notifications for upcoming deadlines and new events.

---

## Health

### `GET /api/health`

Simple ping check. Returns `{ "ok": true }` if the server is running.

---

## Frontend Helper

All frontend API calls go through the `apiFetch()` helper in `script.js`:

```javascript
const API_BASE = "http://localhost:5000/api";

async function apiFetch(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  return await res.json();
}
```

**Examples:**

```javascript
// Load all events
const res = await apiFetch("/events");
const events = res.data;

// Load a single event
const res = await apiFetch("/events/amazon_sde_drive");

// Update an event
const res = await apiFetch("/events/amazon_sde_drive", {
  method: "PUT",
  body: JSON.stringify({ priority: "high", notes: "Confirmed shortlisted" }),
});

// Manually trigger email poll (admin use)
const res = await apiFetch("/cron/poll-emails", {
  method: "POST",
  headers: { "Authorization": "Bearer YOUR_CRON_SECRET" },
});
```