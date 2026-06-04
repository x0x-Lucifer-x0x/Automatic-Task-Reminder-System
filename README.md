# PlacementOS

AI-powered placement tracker that automatically monitors Gmail, extracts hiring events using LLMs, maintains a structured event database, and sends deadline reminders before important placement milestones.

## Demo

* Dashboard Screenshot
* Admin Panel Screenshot
* Architecture Diagram
* Demo Video

---

## Problem

Students often miss internship and placement opportunities because information is scattered across emails, forms, portals, WhatsApp groups, and placement notices.

The goal of PlacementOS is to automate the entire tracking workflow:

1. Read incoming placement emails.
2. Extract structured event information.
3. Track updates over time.
4. Notify students before deadlines.
5. Maintain a searchable placement database.

---

## Key Features

### AI-Powered Email Understanding

* Gmail integration for automatic email retrieval
* LLM-based extraction using Groq (Llama 3)
* Structured conversion of unstructured placement emails

### Event Tracking Engine

* Detects new opportunities
* Identifies updates to existing opportunities
* Avoids duplicate records

### Smart Notifications

* Deadline reminders
* New opportunity alerts
* Major update notifications

### Admin Dashboard

* Gmail authorization status
* System health monitoring
* Event statistics
* Processing logs

---

## System Architecture

```
Gmail Inbox
→ Email Fetcher
→ LLM Extraction Pipeline
→ Event Validation Engine
→ Supabase Database
→ Notification Service
→ Student Dashboard
```

For a detailed breakdown of components, data flow, and design decisions, see [docs/architecture.md](docs/architecture.md).

---

## Technical Challenges

### Extracting Structured Data From Noisy Emails

Placement emails vary significantly in formatting.

Examples:

* Internship drives
* Hackathons
* Assessments
* Placement announcements

The extraction pipeline was designed to normalize these formats into a consistent event schema.

### Update Detection

Many companies send multiple emails regarding the same opportunity.

The system compares incoming information with existing records to determine whether to:

* Create a new event
* Update an existing event
* Ignore duplicate information

### Notification Timing

Students should not receive excessive notifications.

The notification engine only triggers for:

* New opportunities
* Major updates
* Upcoming deadlines

---

## Engineering Decisions

### Why Groq + Llama 3?

* Fast inference
* Low latency
* Suitable for structured extraction

### Why Supabase?

* Managed PostgreSQL
* Authentication support
* Rapid development

### Why Flask?

* Lightweight API layer
* Easy integration with background schedulers

---

## Evaluation

### Extraction Accuracy

Dataset:

* X placement emails

Metrics:

* Event title extraction accuracy
* Deadline extraction accuracy
* Company name extraction accuracy

| Metric               | Score |
| -------------------- | ----- |
| Company Extraction   | X%    |
| Deadline Extraction  | X%    |
| Event Classification | X%    |

### Processing Performance

| Metric                        | Result |
| ----------------------------- | ------ |
| Average Email Processing Time | X sec  |
| Average LLM Response Time     | X sec  |
| Duplicate Detection Accuracy  | X%     |

---

## Failure Analysis

### Case 1

Problem:
Email contained multiple events in a single thread.

Failure:
Incorrect event merging.

Resolution:
Added event segmentation logic before extraction.

### Case 2

Problem:
Deadline mentioned as relative text ("next Friday").

Failure:
Incorrect date normalization.

Resolution:
Introduced date standardization layer.

---

## Repository Structure

```
placementos/
│
├── docs/                         ← Project documentation
│   ├── SETUP_GUIDE.md            ← Installation and configuration guide
│   ├── api.md                    ← API endpoint reference
│   └── architecture.md           ← System design and data flow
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

## Documentation

| Document | Description |
| -------- | ----------- |
| [Setup Guide](docs/SETUP_GUIDE.md) | Prerequisites, environment variables, OAuth flow, running locally |
| [API Reference](docs/api.md) | All endpoints, request/response formats, frontend helper usage |
| [Architecture](docs/architecture.md) | Data flow, component responsibilities, DB schema, deployment |

---

## Quick Start

```bash
# 1. Clone the repo
git clone https://github.com/x0x-Lucifer-x0x/Automatic-Task-Reminder-System
cd Automatic-Task-Reminder-System

# 2. Set up and start the backend
cd backend
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
# Copy .env.example to .env and fill in your keys (see docs/SETUP_GUIDE.md)
python app.py

# 3. Open the frontend
cd ../frontend
python -m http.server 3000
# Visit http://localhost:3000
```

For the full setup (Supabase schema, Gmail OAuth, Groq key), see [docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md).

---

## Future Improvements

* Multi-user support
* Placement recommendation engine
* Resume matching
* Automatic eligibility checking
* Historical placement analytics