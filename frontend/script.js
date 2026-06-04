// ============================================================
// script.js — PlacementOS Frontend
// Calls the Flask backend at http://localhost:5000
// ============================================================

// ── CONFIG ───────────────────────────────────────────────────
// Change this to your deployed backend URL in production.
// e.g. "https://your-backend.railway.app"
const API_BASE = "http://localhost:5000/api";


// ── API HELPER ───────────────────────────────────────────────
// One function for all fetch() calls.
// Handles errors consistently so each page doesn't repeat try/catch.
async function apiFetch(path, options = {}) {
  try {
    const res  = await fetch(`${API_BASE}${path}`, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    const json = await res.json();
    if (!json.ok) {
      console.error(`[API] ${path} error:`, json.error);
    }
    return json;   // Always return the full response object
  } catch (err) {
    console.error(`[API] Network error on ${path}:`, err);
    return { ok: false, error: "Network error — is the backend running?" };
  }
}


// ── DATE HELPERS ─────────────────────────────────────────────

function getTodayString() {
  return new Date().toISOString().split("T")[0];
}

function formatDate(dateStr) {
  if (!dateStr) return "Date TBD";
  const today    = getTodayString();
  const tomorrow = new Date(Date.now() + 86400000).toISOString().split("T")[0];
  if (dateStr === today)    return "Today";
  if (dateStr === tomorrow) return "Tomorrow";
  const d = new Date(dateStr + "T00:00:00");
  return d.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" });
}

function isToday(dateStr)  { return dateStr === getTodayString(); }
function isFuture(dateStr) { return dateStr >  getTodayString(); }
function isPast(dateStr)   { return dateStr <  getTodayString(); }


// ── PRIORITY BADGE ───────────────────────────────────────────
function priorityBadge(priority) {
  const classMap = { high: "priority-high", medium: "priority-medium", low: "priority-low" };
  const cls = classMap[priority] || "priority-low";
  return `<span class="priority-badge ${cls}">${priority}</span>`;
}


// ── EVENT CARD ───────────────────────────────────────────────
function buildEventCard(event, isPastEvent) {
  const shortlisted  = event.shortlisted === "true";
  const highPriority = event.priority === "high";

  let modeText = "";
  if (event.mode === "online")  modeText = "💻 Online";
  if (event.mode === "offline") modeText = "🏢 Offline";

  let checklistPreview = "";
  if (event.checklist && event.checklist.length > 0) {
    const preview = event.checklist.slice(0, 2).map(i => `✓ ${i}`).join("  ");
    const extra   = event.checklist.length > 2 ? `  +${event.checklist.length - 2} more` : "";
    checklistPreview = `<div class="event-checklist-preview">${preview}${extra}</div>`;
  }

  return `
    <a class="event-card ${highPriority ? "high-priority" : ""} ${isPastEvent ? "past" : ""}"
       href="event-detail.html?key=${event.event_key}">
      <div class="event-card-top">
        <div class="event-card-left">
          <div class="event-card-title-row">
            <h3 class="event-title">${event.title}</h3>
            ${shortlisted ? '<span class="badge-shortlisted">SHORTLISTED</span>' : ""}
          </div>
          <div class="event-meta">
            <span>📅 ${formatDate(event.event_date)}</span>
            ${event.event_time ? `<span>🕐 ${event.event_time}</span>` : ""}
            ${event.location   ? `<span>📍 ${event.location.slice(0, 30)}</span>` : ""}
            ${modeText         ? `<span>${modeText}</span>` : ""}
          </div>
          ${checklistPreview}
        </div>
        ${priorityBadge(event.priority)}
      </div>
    </a>
  `;
}


// ── STATS ─────────────────────────────────────────────────────
function renderStats(today, upcoming) {
  const all   = [...today, ...upcoming];
  const grid  = document.getElementById("stats-grid");
  if (!grid) return;

  const stats = [
    { label: "Today",         value: today.length,                                       color: "#6366f1" },
    { label: "Upcoming",      value: upcoming.length,                                     color: "#3b82f6" },
    { label: "High Priority", value: all.filter(e => e.priority === "high").length,       color: "#ef4444" },
    { label: "Shortlisted",   value: all.filter(e => e.shortlisted === "true").length,    color: "#22c55e" },
  ];

  grid.innerHTML = stats.map(s => `
    <div class="stat-card">
      <div class="stat-value" style="color:${s.color}">${s.value}</div>
      <div class="stat-label">${s.label}</div>
    </div>
  `).join("");
}


// ── RENDER SECTION ────────────────────────────────────────────
function renderSection(containerId, title, events, titleClass, isPast) {
  const el = document.getElementById(containerId);
  if (!el || events.length === 0) return;
  el.innerHTML = `
    <h2 class="section-title ${titleClass || ""}">${title}</h2>
    ${events.map(e => buildEventCard(e, isPast)).join("")}
  `;
}


// ── LOADING STATE ─────────────────────────────────────────────
function showLoading(containerId, message = "Loading...") {
  const el = document.getElementById(containerId);
  if (el) el.innerHTML = `<p style="color:var(--muted);font-size:14px;padding:20px 0">${message}</p>`;
}

function showApiError(containerId, message) {
  const el = document.getElementById(containerId);
  if (el) el.innerHTML = `
    <div style="background:#ef444411;border:1px solid #ef444433;border-radius:12px;padding:16px 20px;color:#ef4444;font-size:14px">
      ⚠ ${message}
    </div>`;
}


// ── CHECKLIST (interactive) ───────────────────────────────────
function renderChecklist(container, items) {
  if (!container || !items || items.length === 0) return;
  container.innerHTML = items.map((text, i) => `
    <div class="checklist-item" data-index="${i}">
      <div class="checklist-box" id="box-${i}">
        <span class="checklist-check">✓</span>
      </div>
      <span class="checklist-text" id="label-${i}">${text}</span>
    </div>
  `).join("");

  container.querySelectorAll(".checklist-item").forEach(item => {
    item.addEventListener("click", () => {
      const idx = item.dataset.index;
      document.getElementById(`box-${idx}`).classList.toggle("checked");
      document.getElementById(`label-${idx}`).classList.toggle("done");
    });
  });
}


// ── DASHBOARD INIT ────────────────────────────────────────────
// Called when index.html loads.
// Fetches /api/events from the Flask backend.
async function initDashboard() {
  showLoading("section-upcoming", "Fetching events...");

  // ★ FETCH from backend ★
  // GET http://localhost:5000/api/events
  const response = await apiFetch("/events");

  if (!response.ok) {
    showApiError("section-upcoming", response.error || "Could not load events");
    return;
  }

  const events   = response.data || [];
  const today    = events.filter(e => e.event_date && isToday(e.event_date));
  const upcoming = events.filter(e => !e.event_date || isFuture(e.event_date));
  const past     = events.filter(e => e.event_date && isPast(e.event_date));

  // Clear loading state
  ["section-today", "section-upcoming", "section-past"].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.innerHTML = "";
  });

  renderStats(today, upcoming);
  renderSection("section-today",    "Today",       today,    "today", false);
  renderSection("section-upcoming", "Upcoming",    upcoming, "",      false);
  renderSection("section-past",     "Past Events", past,     "past",  true);

  const empty = document.getElementById("empty-state");
  if (empty) {
    empty.style.display = (today.length === 0 && upcoming.length === 0) ? "block" : "none";
  }
}


// ── RUN ───────────────────────────────────────────────────────
// Only run dashboard logic on index.html (where stats-grid exists)
if (document.getElementById("stats-grid")) {
  initDashboard();
}
