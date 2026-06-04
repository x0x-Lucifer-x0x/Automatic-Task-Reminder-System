# PlacementOS — Architecture

## Overview

PlacementOS is built as a decoupled system: a static HTML/JS frontend communicates with a Python Flask backend via a REST API. All persistent state lives in Supabase (PostgreSQL). Background jobs run on APScheduler in development and an external cron service in production.

---

## High-Level Data Flow

```
Gmail Inbox
    │
    │  every 5 minutes (APScheduler / external cron)
    ▼
POST /api/cron/poll-emails
    │
    ├─ gmail_service.py        fetch emails since last poll timestamp
    │
    ├─ groq_service.py         send each email to Groq (Llama 3)
    │                           returns structured JSON:
    │                           { event_key, title, date, priority, checklist, ... }
    │
    ├─ event_engine.py         compare with existing DB row:
    │                           → new event?    INSERT + push notification
    │                           → major update? UPDATE + push notification
    │                           → minor update? UPDATE silently
    │                           → no change?    log only
    │
    ├─ supabase_service.py     write to events, event_updates, cron_logs tables
    │
    └─ notification_service.py send Firebase push to registered devices


Browser (index.html / Dashboard)
    │
    │  on page load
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
    ├─ GET /api/admin/stats         counts
    ├─ GET /api/admin/logs          cron history
    └─ GET /api/admin/gmail-status  OAuth status
```

---

## Component Responsibilities

### Frontend (`frontend/`)

Static HTML/CSS/JS — no build step required.

| File | Responsibility |
|------|----------------|
| `index.html` + `script.js` | Dashboard: event cards split into today / upcoming / past |
| `event-detail.html` | Full view for a single event (checklist, notes, timeline) |
| `admin.html` + `admin.js` | System health: stats, cron logs, Gmail auth status |
| `style.css` | All styles |

### Backend (`backend/`)

Python Flask REST API. Entry point: `app.py`.

**Routes** (`routes/`) — thin HTTP layer, no business logic:

| File | Endpoints |
|------|-----------|
| `events.py` | `GET/PUT/DELETE /api/events/...` |
| `admin.py` | `GET /api/admin/stats`, `/logs`, `/gmail-status` |
| `auth.py` | `GET /api/auth/gmail` (OAuth flow) |
| `cron.py` | `POST /api/cron/poll-emails`, `/send-notifications` |

**Services** (`services/`) — all business logic:

| File | Responsibility |
|------|----------------|
| `gmail_service.py` | Gmail OAuth token management; fetches raw emails |
| `groq_service.py` | Sends email text to Groq API; parses structured JSON response |
| `event_engine.py` | Insert / update / skip decision logic |
| `supabase_service.py` | All DB reads and writes |
| `notification_service.py` | Firebase Admin SDK; sends FCM push notifications |

---

## Database Schema (Supabase / PostgreSQL)

Three tables, defined in `backend/schema.sql`:

**`events`** — one row per unique placement opportunity
```
event_key       TEXT PRIMARY KEY   slug identifier (e.g. amazon_sde_drive)
title           TEXT
company         TEXT
deadline        TIMESTAMPTZ
priority        TEXT               low / medium / high
status          TEXT               active / closed / unknown
checklist       JSONB
notes           TEXT
last_email_at   TIMESTAMPTZ
created_at      TIMESTAMPTZ
updated_at      TIMESTAMPTZ
```

**`event_updates`** — audit log; one row per change
```
id              UUID PRIMARY KEY
event_key       TEXT (FK → events)
change_type     TEXT               insert / major_update / minor_update
diff            JSONB
created_at      TIMESTAMPTZ
```

**`cron_logs`** — one row per poll run
```
id              UUID PRIMARY KEY
run_at          TIMESTAMPTZ
emails_fetched  INT
events_inserted INT
events_updated  INT
error           TEXT
```

**`app_config`** — key/value store for runtime config (e.g. Gmail refresh token, last poll timestamp)
```
key             TEXT PRIMARY KEY
value           TEXT
updated_at      TIMESTAMPTZ
```

---

## Key Design Decisions

### Event Identity (`event_key`)

Every event is identified by a slug derived by Groq from the email content (e.g. `amazon_sde_drive_2024`). This slug is used as the primary key, which means:
- Subsequent emails about the same opportunity are treated as updates, not new rows.
- The system is idempotent — re-processing an email never creates duplicates.

### Update Classification

`event_engine.py` classifies each incoming extraction as one of four outcomes:

| Outcome | Trigger | Side Effect |
|---------|---------|-------------|
| `insert` | `event_key` not in DB | New DB row + push notification |
| `major_update` | Deadline or status changed | DB update + push notification |
| `minor_update` | Notes or checklist changed | DB update, no notification |
| `skip` | No diff detected | Log only |

### LLM Extraction Strategy

Each email is sent to Groq (Llama 3) with a structured prompt that requests JSON output. The response schema is validated before writing to the DB. If Groq returns invalid JSON or a low-confidence extraction, the email is logged and skipped.

### Notification Timing

The notification job (`/api/cron/send-notifications`) runs every minute and queries for events whose deadline is within a configurable window (default: 24 hours). A `notified_at` timestamp prevents duplicate notifications for the same event.

---

## Deployment

### Development

```
Browser  →  http://localhost:3000  (python -m http.server)
              ↓ API calls
Flask    →  http://localhost:5000
              ↓
Supabase →  https://xxxx.supabase.co
```

APScheduler runs poll + notification jobs automatically in the same process as Flask.

### Production (e.g. Railway / Render / Fly.io)

- Set `FLASK_ENV=production` to disable APScheduler (prevents double-running on multi-worker deployments).
- Use an external cron service (cron-job.org, GitHub Actions, etc.) to POST to `/api/cron/poll-emails` with the `Authorization` header.
- Serve the frontend from a CDN or static host (Netlify, Vercel, GitHub Pages).
- Update CORS `origins` in `app.py` to your frontend domain.