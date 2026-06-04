// ============================================================
// admin.js — Admin page
// Fetches real data from the Flask backend.
// ============================================================

// Uses the same API_BASE defined in script.js
// (script.js is loaded before admin.js in admin.html)

function timeAgo(isoString) {
  const diff = Math.floor((Date.now() - new Date(isoString)) / 1000);
  if (diff < 60)    return `${diff}s ago`;
  if (diff < 3600)  return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  return `${Math.floor(diff / 86400)}d ago`;
}

function renderAdminStats(stats) {
  const grid = document.getElementById("admin-stats-grid");
  if (!grid) return;
  const items = [
    { label: "Total events",     value: stats.total_events,     color: "#6366f1" },
    { label: "High priority",    value: stats.high_priority,    color: "#ef4444" },
    { label: "Shortlisted",      value: stats.shortlisted,      color: "#22c55e" },
    { label: "Emails processed", value: stats.processed_emails, color: "#3b82f6" },
  ];
  grid.innerHTML = items.map(s => `
    <div class="stat-card">
      <div class="stat-value" style="color:${s.color}">${s.value}</div>
      <div class="stat-label">${s.label}</div>
    </div>
  `).join("");
}

function renderLastRunStatus(log) {
  const el = document.getElementById("last-run-status");
  if (!el || !log) return;
  const isError = !!log.error;
  el.innerHTML = `
    <div class="alert ${isError ? "alert-error" : "alert-success"}" style="margin-bottom:24px">
      <div class="alert-title">
        ${isError ? "✗ Last cron run failed" : "✓ Last cron run successful"}
      </div>
      <div class="alert-meta" style="font-size:13px;color:var(--muted);margin-top:4px">
        ${timeAgo(log.ran_at)} · ${log.duration_ms}ms ·
        ${log.emails_found} found, ${log.processed} processed, ${log.skipped} skipped
      </div>
      ${isError ? `<div style="margin-top:8px;font-size:13px;color:#ef4444;font-family:monospace">${log.error}</div>` : ""}
    </div>
  `;
}

function renderCronTable(logs) {
  const tbody = document.getElementById("cron-tbody");
  if (!tbody) return;
  if (logs.length === 0) {
    tbody.innerHTML = `<tr><td colspan="6" class="table-empty">No cron runs yet.</td></tr>`;
    return;
  }
  tbody.innerHTML = logs.map((log, i) => `
    <tr style="${i % 2 !== 0 ? "background:var(--bg3)" : ""}">
      <td class="muted">${timeAgo(log.ran_at)}</td>
      <td>${log.emails_found}</td>
      <td class="success">${log.processed}</td>
      <td class="muted">${log.skipped}</td>
      <td class="muted">${log.duration_ms}ms</td>
      <td>${log.error
        ? '<span style="color:#ef4444">✗ Error</span>'
        : '<span style="color:#22c55e">✓ OK</span>'}</td>
    </tr>
  `).join("");
}

function renderSkipReasons(log) {
  const section = document.getElementById("skip-reasons-section");
  const list    = document.getElementById("skip-reasons-list");
  if (!section || !list || !log) return;
  const reasons = log.skip_reasons || {};
  if (Object.keys(reasons).length === 0) return;
  section.style.display = "block";
  list.innerHTML = Object.entries(reasons).map(([reason, count]) => `
    <div class="skip-reason-row">
      <span class="skip-reason-label">${reason}</span>
      <span class="skip-reason-count">${count}</span>
    </div>
  `).join("");
}

// ── MANUAL CRON TRIGGER ───────────────────────────────────────
// Lets the admin trigger email polling manually from the UI
async function triggerPollEmails() {
  const btn = document.getElementById("trigger-poll-btn");
  if (btn) { btn.disabled = true; btn.textContent = "Polling..."; }

  // POST to /api/cron/poll-emails with secret in header
  const response = await apiFetch("/cron/poll-emails", {
    method: "POST",
    headers: {
      "Content-Type":  "application/json",
      "Authorization": `Bearer ${window.CRON_SECRET || ""}`,
    },
  });

  if (btn) { btn.disabled = false; btn.textContent = "Poll Emails Now"; }

  if (response.ok) {
    alert(`Done! Processed: ${response.data?.processed || 0} emails`);
    initAdmin(); // Refresh stats
  } else {
    alert(`Error: ${response.error}`);
  }
}


// ── ADMIN INIT ────────────────────────────────────────────────
async function initAdmin() {
  // ★ 1. Fetch stats from backend ★
  // GET http://localhost:5000/api/admin/stats
  const statsRes = await apiFetch("/admin/stats");
  if (statsRes.ok) renderAdminStats(statsRes.data);

  // ★ 2. Fetch cron logs from backend ★
  // GET http://localhost:5000/api/admin/logs
  const logsRes = await apiFetch("/admin/logs");
  if (logsRes.ok) {
    const logs = logsRes.data || [];
    renderLastRunStatus(logs[0]);
    renderCronTable(logs);
    renderSkipReasons(logs[0]);
  }

  // ★ 3. Check Gmail authorization status ★
  // GET http://localhost:5000/api/admin/gmail-status
  const gmailRes = await apiFetch("/admin/gmail-status");
  if (gmailRes.ok && !gmailRes.data?.authorized) {
    document.getElementById("gmail-warning").style.display = "block";
  }
}

// Run only on admin page
if (document.getElementById("admin-stats-grid")) {
  initAdmin();
}
