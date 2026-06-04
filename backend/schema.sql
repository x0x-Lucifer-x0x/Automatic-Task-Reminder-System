-- ============================================================
-- PlacementOS — Supabase Database Schema
-- Run this entire file in the Supabase SQL Editor once.
-- Dashboard → SQL Editor → New Query → Paste → Run
-- ============================================================


-- ── EVENTS ──────────────────────────────────────────────────
-- One row per unique placement event.
-- event_key is the slug used in URLs (e.g. "amazon_sde_drive")
CREATE TABLE IF NOT EXISTS events (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_key       TEXT UNIQUE NOT NULL,
    title           TEXT NOT NULL,
    event_date      DATE,
    event_time      TEXT,                       -- "HH:MM" string
    location        TEXT,
    mode            TEXT DEFAULT 'unknown',     -- online / offline / unknown
    compulsory      BOOLEAN DEFAULT FALSE,
    priority        TEXT DEFAULT 'medium',      -- high / medium / low
    shortlisted     TEXT DEFAULT 'unknown',     -- true / false / unknown
    eligible        TEXT DEFAULT 'unknown',
    company_name    TEXT,
    company_role    TEXT,
    company_ctc     TEXT,
    company_deadline DATE,
    requirements    TEXT[] DEFAULT '{}',        -- array of strings
    warnings        TEXT[] DEFAULT '{}',
    checklist       TEXT[] DEFAULT '{}',
    notes           TEXT,
    last_email_id   TEXT,                       -- Gmail message ID that last updated this
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Auto-update updated_at whenever a row changes
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER events_updated_at
    BEFORE UPDATE ON events
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();


-- ── PROCESSED EMAILS ────────────────────────────────────────
-- Tracks which Gmail message IDs we've already handled.
-- Prevents processing the same email twice (deduplication).
CREATE TABLE IF NOT EXISTS processed_emails (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email_id   TEXT UNIQUE NOT NULL,    -- Gmail message ID
    subject    TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);


-- ── EVENT UPDATES ────────────────────────────────────────────
-- Audit log: every time an event is touched, we record what changed.
-- Useful for debugging and history.
CREATE TABLE IF NOT EXISTS event_updates (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_key   TEXT NOT NULL,
    update_type TEXT NOT NULL,          -- new_event / minor_update / major_update / no_change / irrelevant_update
    email_id    TEXT,
    diff        JSONB DEFAULT '{}',     -- the fields that changed
    created_at  TIMESTAMPTZ DEFAULT NOW()
);


-- ── CRON LOGS ────────────────────────────────────────────────
-- One row per cron job run. Shown on the Admin dashboard.
CREATE TABLE IF NOT EXISTS cron_logs (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    ran_at        TIMESTAMPTZ DEFAULT NOW(),
    emails_found  INT DEFAULT 0,
    processed     INT DEFAULT 0,
    skipped       INT DEFAULT 0,
    skip_reasons  JSONB DEFAULT '{}',
    duration_ms   INT DEFAULT 0,
    error         TEXT                 -- NULL if no error
);


-- ── APP CONFIG ───────────────────────────────────────────────
-- Generic key-value store for app settings.
-- Used for: gmail_refresh_token, last_email_poll_timestamp
CREATE TABLE IF NOT EXISTS app_config (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW()
);


-- ── SCHEDULED NOTIFICATIONS ─────────────────────────────────
-- Pre-event reminders created by the event engine.
-- The cron job reads this table and fires push notifications at the right time.
CREATE TABLE IF NOT EXISTS scheduled_notifications (
    id        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_key TEXT NOT NULL,
    title     TEXT NOT NULL,
    body      TEXT NOT NULL,
    send_at   TIMESTAMPTZ NOT NULL,
    priority  TEXT DEFAULT 'medium',
    sent      BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);


-- ── DEVICE TOKENS ────────────────────────────────────────────
-- FCM device tokens from Android/iOS apps.
-- Used to send push notifications via Firebase.
CREATE TABLE IF NOT EXISTS device_tokens (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    fcm_token  TEXT UNIQUE NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);


-- ── ROW LEVEL SECURITY ───────────────────────────────────────
-- Enable RLS on all tables.
-- The backend uses the SERVICE_ROLE key which bypasses RLS,
-- so we just need to make sure the anon key cannot read sensitive data.

ALTER TABLE events                  ENABLE ROW LEVEL SECURITY;
ALTER TABLE processed_emails        ENABLE ROW LEVEL SECURITY;
ALTER TABLE event_updates           ENABLE ROW LEVEL SECURITY;
ALTER TABLE cron_logs               ENABLE ROW LEVEL SECURITY;
ALTER TABLE app_config              ENABLE ROW LEVEL SECURITY;
ALTER TABLE scheduled_notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE device_tokens           ENABLE ROW LEVEL SECURITY;

-- Allow public read on events (dashboard is public for now)
-- Remove this policy if you want to add login
CREATE POLICY "events_public_read" ON events
    FOR SELECT USING (true);

-- All other tables: no anon access (backend uses service role only)


-- ── INDEXES ──────────────────────────────────────────────────
-- Speed up common queries
CREATE INDEX IF NOT EXISTS idx_events_event_key     ON events (event_key);
CREATE INDEX IF NOT EXISTS idx_events_event_date    ON events (event_date);
CREATE INDEX IF NOT EXISTS idx_events_priority      ON events (priority);
CREATE INDEX IF NOT EXISTS idx_processed_email_id   ON processed_emails (email_id);
CREATE INDEX IF NOT EXISTS idx_sched_notif_send_at  ON scheduled_notifications (send_at, sent);
CREATE INDEX IF NOT EXISTS idx_cron_logs_ran_at     ON cron_logs (ran_at DESC);
