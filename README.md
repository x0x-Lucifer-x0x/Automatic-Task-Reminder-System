# PlacementOS — Full Stack Setup Guide

A placement email tracker that automatically reads your Gmail,
uses Groq AI (Llama 3) to extract event details, stores everything
in Supabase, and sends Firebase push notifications before deadlines.

---

## Project Structure

```
placementos/
│
├── frontend/                     ← Static HTML/CSS/JS (open in browser)
│   ├── index.html                ← Dashboard page
│   ├── admin.html                ← Admin / system health page
│   ├── event-detail.html         ← Single event detail view
│   ├── style.css                 ← All styles
│   ├── script.js                 ← Dashboard logic + shared API helpers
│   └── admin.js                  ← Admin page logic
│
├── backend/                      ← Python Flask API server
│   ├── app.py                    ← Entry point — run this to start server
│   ├── config.py                 ← All env vars loaded in one place
│   ├── schema.sql                ← Run once in Supabase SQL editor
│   ├── requirements.txt          ← Python dependencies
│   ├── .env                      ← Your secrets (never commit this)
│   │
│   ├── routes/                   ← URL endpoints grouped by feature
│   │   ├── events.py             ← GET/PUT/DELETE /api/events/...
│   │   ├── admin.py              ← GET /api/admin/stats, /logs, /gmail-status
│   │   ├── auth.py               ← Gmail OAuth /api/auth/gmail
│   │   └── cron.py               ← POST /api/cron/poll-emails (protected)
│   │
│   ├── services/                 ← Business logic, one file per integration
│   │   ├── supabase_service.py   ← All database operations
│   │   ├── groq_service.py       ← Groq AI email parsing
│   │   ├── gmail_service.py      ← Gmail OAuth + email fetching
│   │   ├── notification_service.py ← Firebase push notifications
│   │   └── event_engine.py       ← Decides insert/update/skip logic
│   │
│   └── utils/
│       └── helpers.py            ← success(), error(), @require_cron_secret
│
└── README.md
```

---

## Step 1 — Prerequisites

- Python 3.10 or newer
- A Supabase account (free): https://supabase.com
- A Groq account + API key: https://console.groq.com
- A Google Cloud project with Gmail API enabled
- (Optional) Firebase project for push notifications

---

## Step 2 — Supabase Setup

1. Create a new Supabase project at https://supabase.com
2. Go to **SQL Editor → New Query**
3. Paste the entire contents of `backend/schema.sql` and click **Run**
4. Go to **Project Settings → API**
5. Copy:
   - **Project URL** → `SUPABASE_URL`
   - **anon public key** → `NEXT_PUBLIC_SUPABASE_ANON_KEY`
   - **service_role secret key** → `SUPABASE_SERVICE_KEY`

---

## Step 3 — Groq API Key

1. Sign up at https://console.groq.com
2. Create an API key
3. Copy it → `GROQ_API_KEY`

---

## Step 4 — Gmail OAuth Setup

1. Go to https://console.cloud.google.com
2. Create a new project (or use existing)
3. Enable the **Gmail API** (APIs & Services → Library → Gmail API)
4. Go to **APIs & Services → Credentials → Create Credentials → OAuth 2.0 Client ID**
5. Application type: **Web application**
6. Add authorized redirect URI: `http://localhost:5000/api/auth/gmail/callback`
7. Copy **Client ID** → `GMAIL_CLIENT_ID`
8. Copy **Client Secret** → `GMAIL_CLIENT_SECRET`

**Getting the Refresh Token (one-time):**

After starting the backend (Step 6), visit:
```
http://localhost:5000/api/auth/gmail?secret=YOUR_CRON_SECRET
```
Log in with your Gmail account, grant permission.
The refresh token will be saved to the database automatically.
You'll also see it printed in the terminal — copy it to `.env` as `GMAIL_REFRESH_TOKEN`.

---

## Step 5 — Fill in .env

Edit `backend/.env`:

```env
NEXT_PUBLIC_SUPABASE_URL=https://xxxx.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=eyJ...
SUPABASE_URL=https://xxxx.supabase.co
SUPABASE_SERVICE_KEY=eyJ...

GMAIL_CLIENT_ID=xxxx.apps.googleusercontent.com
GMAIL_CLIENT_SECRET=GOCSPX-xxxx
GMAIL_REDIRECT_URI=http://localhost:5000/api/auth/gmail/callback
GMAIL_REFRESH_TOKEN=                          ← fill after Step 4 OAuth flow

GROQ_API_KEY=gsk_xxxx

FIREBASE_PROJECT_ID=your-project-id          ← optional, for push notifications
FIREBASE_CLIENT_EMAIL=firebase-adminsdk@...
FIREBASE_PRIVATE_KEY="-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----\n"

CRON_SECRET=generate_a_long_random_string_here
FLASK_SECRET_KEY=another_random_string
FLASK_ENV=development
```

Generate secrets:
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

---

## Step 6 — Install & Run Backend

```bash
# Navigate to backend folder
cd placementos/backend

# Create a virtual environment (keeps dependencies isolated)
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate
# On Mac/Linux:
source venv/bin/activate

# Install all dependencies
pip install -r requirements.txt

# Start the Flask server
python app.py
```

You should see:
```
[CONFIG] All required environment variables are loaded.
[SCHEDULER] Background jobs started (poll: 5min, notifications: 1min)
PlacementOS backend running at http://localhost:5000
```

---

## Step 7 — Open Frontend

Simply open `frontend/index.html` in your browser.

**Important:** Because the frontend makes API calls to `localhost:5000`,
you need the backend running first.

For the best experience, serve the frontend with a simple server:
```bash
# From the frontend/ folder:
python -m http.server 3000
# Then open http://localhost:3000
```

---

## API Endpoints

All responses follow this format:
```json
{ "ok": true,  "data": {...},  "message": "OK" }
{ "ok": false, "error": "...", "details": "..." }
```

### Events

| Method | Endpoint                    | Description                    |
|--------|-----------------------------|--------------------------------|
| GET    | `/api/events/`              | All events (dashboard data)    |
| GET    | `/api/events/<event_key>`   | Single event by slug           |
| PUT    | `/api/events/<event_key>`   | Update event fields            |
| DELETE | `/api/events/<event_key>`   | Delete an event                |

### Admin

| Method | Endpoint                    | Description                         |
|--------|-----------------------------|-------------------------------------|
| GET    | `/api/admin/stats`          | Event counts, email processed count |
| GET    | `/api/admin/logs`           | Last 20 cron run logs               |
| GET    | `/api/admin/gmail-status`   | Is Gmail authorized?                |
| POST   | `/api/admin/device-token`   | Register FCM push token             |

### Auth

| Method | Endpoint                    | Description                              |
|--------|-----------------------------|------------------------------------------|
| GET    | `/api/auth/gmail`           | Redirect to Gmail OAuth (needs secret)   |
| GET    | `/api/auth/gmail/callback`  | OAuth callback — saves refresh token     |

### Cron (protected by CRON_SECRET)

| Method | Endpoint                        | Description                         |
|--------|---------------------------------|-------------------------------------|
| POST   | `/api/cron/poll-emails`         | Fetch Gmail, run Groq, update DB    |
| POST   | `/api/cron/send-notifications`  | Send due push notifications         |

### Health

| Method | Endpoint       | Description       |
|--------|----------------|-------------------|
| GET    | `/api/health`  | Server ping check |

---

## How Frontend Calls the Backend

Every API call in the frontend goes through the `apiFetch()` helper in `script.js`:

```javascript
// Defined once in script.js
const API_BASE = "http://localhost:5000/api";

async function apiFetch(path, options = {}) {
  const res  = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  return await res.json();
}
```

**Example calls:**

```javascript
// 1. Load dashboard events
const res = await apiFetch("/events");
const events = res.data;

// 2. Load single event
const res = await apiFetch("/events/amazon_sde_drive");
const event = res.data;

// 3. Load admin stats
const res = await apiFetch("/admin/stats");

// 4. Update an event manually
const res = await apiFetch("/events/amazon_sde_drive", {
  method: "PUT",
  body: JSON.stringify({ priority: "high", notes: "Confirmed shortlisted" }),
});

// 5. Manually trigger email poll (from admin UI)
const res = await apiFetch("/cron/poll-emails", {
  method: "POST",
  headers: { "Authorization": "Bearer YOUR_CRON_SECRET" },
});
```

---

## Complete Data Flow

```
Gmail Inbox
    │
    │ (every 5 minutes, via APScheduler)
    ▼
POST /api/cron/poll-emails
    │
    ├─ gmail_service.py  →  fetch emails since last poll timestamp
    │
    ├─ groq_service.py   →  send each email to Groq (Llama 3)
    │                        returns structured JSON:
    │                        { event_key, title, date, priority, checklist, ... }
    │
    ├─ event_engine.py   →  compare with existing DB row
    │                        → new event?    INSERT + push notification
    │                        → major update? UPDATE + push notification
    │                        → minor update? UPDATE silently
    │                        → no change?    just log it
    │
    ├─ supabase_service.py → write to events, event_updates, cron_logs tables
    │
    └─ notification_service.py → send Firebase push to registered devices


Browser (index.html)
    │
    │ on page load
    ▼
GET /api/events  →  supabase_service.get_all_events()  →  [ ...events ]
    │
    └─ script.js splits into today / upcoming / past → renders event cards


Browser (event-detail.html?key=amazon_sde_drive)
    │
    ▼
GET /api/events/amazon_sde_drive  →  single event  →  renders detail view


Browser (admin.html)
    │
    ├─ GET /api/admin/stats         →  counts
    ├─ GET /api/admin/logs          →  cron history
    └─ GET /api/admin/gmail-status  →  authorized?
```

---

## Cron in Production

In development, APScheduler automatically calls the cron endpoints every 5 minutes.

In production (e.g. Railway, Render, Fly.io), set up an external cron service:

**Option A — cron-job.org (free)**
1. Sign up at https://cron-job.org
2. Add a job: `POST https://your-backend.com/api/cron/poll-emails`
3. Add header: `Authorization: Bearer YOUR_CRON_SECRET`
4. Schedule: every 5 minutes

**Option B — Set FLASK_ENV=production**
APScheduler will not start automatically in production mode,
preventing resource waste on serverless platforms.

---

## Troubleshooting

**"CORS error" in browser console**
→ Backend is not running. Start it with `python app.py`.

**"Gmail refresh token not found"**
→ Visit `http://localhost:5000/api/auth/gmail?secret=YOUR_CRON_SECRET` to authorize.

**"Groq API error"**
→ Check your `GROQ_API_KEY` in `.env`. Make sure it starts with `gsk_`.

**"Supabase error"**
→ Check `SUPABASE_URL` and `SUPABASE_SERVICE_KEY`. Make sure schema.sql was run.

**Events not appearing on dashboard**
→ Trigger a manual poll: `POST /api/cron/poll-emails` or wait 5 minutes.

---

## Security Notes

- The `.env` file is listed in `.gitignore` — **never commit it**
- `SUPABASE_SERVICE_KEY` bypasses Row Level Security — backend only
- `CRON_SECRET` protects `/api/cron/*` from unauthorized external calls
- Gmail refresh token is stored in both `.env` and the `app_config` DB table
- In production, change CORS `origins: "*"` to your actual frontend domain
