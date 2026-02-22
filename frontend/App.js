/* ════════════════════════════════════════════════════════
   SENTIUS OUTREACH — App.js  (pure vanilla JS, no deps)
   ════════════════════════════════════════════════════════ */

const API = 'http://localhost:8000';
let currentJobId = null;
let pollInterval = null;
let selectedFile  = null;
const toggleState = {};

/* ══ INIT ══════════════════════════════════════════════════ */
document.addEventListener('DOMContentLoaded', () => {
  checkApi();
  drawChart();
  fetchLedger();
  loadSettings();
});

/* ══ NAVIGATION ════════════════════════════════════════════ */
function navigate(page, btn) {
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
  document.getElementById('page-' + page).classList.add('active');
  if (btn) btn.classList.add('active');
  if (page === 'ledger') fetchLedger();
  if (page === 'settings') loadSettings();
}

function switchTab(tab, btn) {
  document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.camp-tab').forEach(b => b.classList.remove('active'));
  document.getElementById('tab-' + tab).classList.add('active');
  if (btn) btn.classList.add('active');
}

/* ══ TOGGLE ════════════════════════════════════════════════ */
function toggleSwitch(id) {
  const el = document.getElementById(id);
  el.classList.toggle('on');
  toggleState[id] = el.classList.contains('on');
}

function isOn(id) { return !!toggleState[id]; }

/* ══ API HEALTH ════════════════════════════════════════════ */
async function checkApi() {
  const el = document.getElementById('api-status');
  try {
    const res = await fetch(API + '/');
    if (res.ok) {
      el.className = 'api-status online';
      el.innerHTML = '<span class="status-dot"></span> API Online';
      const data = await res.json();
      updateDashboardMetrics(data);
    } else { throw new Error(); }
  } catch {
    el.className = 'api-status offline';
    el.innerHTML = '<span class="status-dot"></span> API Offline';
  }
}

function updateDashboardMetrics(data) {
  // Just show some reasonable values when API is live
  // In real use, you'd pull from /ledger summary
}

/* ══ CHART ═════════════════════════════════════════════════ */
function drawChart() {
  const svg = document.getElementById('chart-svg');
  if (!svg) return;
  const W = 700, H = 130;
  const series = [
    { color: '#3b82f6', data: [20,30,45,38,55,70,82,75,88,95] },
    { color: '#22c55e', data: [10,18,25,20,32,45,55,50,60,65] },
    { color: '#eab308', data: [5, 8,12, 9,15,20,28,22,30,35] },
    { color: '#06b6d4', data: [3, 5, 8, 6,10,14,18,15,22,25] },
  ];
  const max = 100;
  let html = '<defs>';
  series.forEach((s, i) => {
    html += `<linearGradient id="g${i}" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="${s.color}" stop-opacity="0.3"/>
      <stop offset="100%" stop-color="${s.color}" stop-opacity="0.02"/>
    </linearGradient>`;
  });
  html += '</defs>';

  series.forEach((s, i) => {
    const pts = s.data.map((v, j) => {
      const x = (j / (s.data.length - 1)) * W;
      const y = H - (v / max) * H;
      return [x, y];
    });
    const polyPts = pts.map(p => p.join(',')).join(' ');
    const areaPts = `0,${H} ${polyPts} ${W},${H}`;
    html += `<polygon points="${areaPts}" fill="url(#g${i})"/>`;
    html += `<polyline points="${polyPts}" fill="none" stroke="${s.color}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>`;
  });
  svg.innerHTML = html;
}

/* ══ FILE HANDLING ═════════════════════════════════════════ */
function handleDrop(e) {
  e.preventDefault();
  const dz = document.getElementById('dropzone');
  dz.classList.remove('drag-over');
  const file = e.dataTransfer.files[0];
  if (file && file.name.endsWith('.csv')) setFile(file);
  else showError('launch-error', 'Please upload a .csv file');
}

function handleFileSelect(input) {
  if (input.files[0]) setFile(input.files[0]);
}

function setFile(file) {
  selectedFile = file;
  const dz = document.getElementById('dropzone');
  dz.classList.add('has-file');
  document.getElementById('dz-icon').textContent = '✅';
  document.getElementById('dz-text').textContent = file.name;
  document.getElementById('dz-sub').textContent = (file.size / 1024).toFixed(1) + ' KB';
  hideError('launch-error');
}

/* ══ LAUNCH CAMPAIGN ════════════════════════════════════════ */
async function launchCampaign() {
  if (!selectedFile) { showError('launch-error', 'Please select a CSV file first'); return; }
  const btn = document.getElementById('launch-btn');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span> Starting Pipeline...';
  hideError('launch-error');

  try {
    const form = new FormData();
    form.append('file', selectedFile);
    const params = new URLSearchParams();
    const limit = document.getElementById('cfg-limit').value;
    if (limit) params.set('limit', limit);
    params.set('delay',     document.getElementById('cfg-delay').value     || 3);
    params.set('threshold', document.getElementById('cfg-threshold').value || 5);
    params.set('min_score', document.getElementById('cfg-minscore').value  || 70);
    params.set('auto',      isOn('tog-auto'));
    params.set('force',     isOn('tog-force'));

    const res  = await fetch(`${API}/run?${params}`, { method: 'POST', body: form });
    const data = await res.json();
    if (data.job_id) {
      currentJobId = data.job_id;
      startPolling();
      switchTab('monitor', document.querySelectorAll('.camp-tab')[2]);
      document.getElementById('monitor-empty').style.display   = 'none';
      document.getElementById('monitor-content').style.display = 'block';
      document.getElementById('job-id-label').textContent = 'Job: ' + data.job_id.slice(0,8) + '…';
    } else {
      showError('launch-error', data.detail || 'Failed to start job');
    }
  } catch {
    showError('launch-error', 'Could not connect to API. Make sure the server is running on port 8000.');
  }
  btn.disabled = false;
  btn.innerHTML = '✈️ Launch Outreach Pipeline';
}

/* ══ POLL JOB ═══════════════════════════════════════════════ */
function startPolling() {
  if (pollInterval) clearInterval(pollInterval);
  pollJob();
  pollInterval = setInterval(pollJob, 3000);
}

async function pollJob() {
  if (!currentJobId) return;
  try {
    const res  = await fetch(`${API}/jobs/${currentJobId}`);
    const data = await res.json();
    updateMonitor(data);
    if (data.pending_review_count > 0) fetchPendingReviews();
    if (data.status === 'complete') clearInterval(pollInterval);
  } catch {}
}

function updateMonitor(data) {
  const p = data.progress || {};
  const total = p.total || 1, done = p.done || 0;
  const pct   = Math.round((done / total) * 100);

  const statusColors = { queued:'#f59e0b', running:'#3b82f6', complete:'#22c55e', awaiting_review:'#8b5cf6' };
  const sc = statusColors[data.status] || '#6b7280';
  document.getElementById('job-status-label').style.color   = sc;
  document.getElementById('job-status-label').textContent   = '● ' + data.status.replace(/_/g,' ').toUpperCase();
  document.getElementById('job-progress-bar').style.width   = pct + '%';
  document.getElementById('job-progress-label').textContent = done + '/' + total;
  document.getElementById('js-sent').textContent      = p.sent      || 0;
  document.getElementById('js-skipped').textContent   = p.skipped   || 0;
  document.getElementById('js-discarded').textContent = p.discarded || 0;
  document.getElementById('js-failed').textContent    = p.failed    || 0;
  document.getElementById('js-reviewing').textContent = p.awaiting_review || 0;
}

async function fetchPendingReviews() {
  if (!currentJobId) return;
  try {
    const res  = await fetch(`${API}/jobs/${currentJobId}/pending-review`);
    const data = await res.json();
    renderReviews(data.items || []);
  } catch {}
}

function renderReviews(items) {
  const container = document.getElementById('pending-reviews-section');
  if (!items.length) { container.innerHTML = ''; return; }
  let html = `<div style="font-size:14px;font-weight:600;color:#1e293b;margin-bottom:12px">
    📬 Awaiting Review (${items.length})
  </div>`;
  items.forEach(item => {
    const tierIcon = { startup:'🌱', 'mid-size':'🏢', enterprise:'🏦' }[item.company_tier] || '🏢';
    const id = 'rc_' + item.client_key.replace(/[^a-z0-9]/gi,'');
    html += `
    <div class="review-card" id="card-${id}">
      <div class="rc-top" onclick="toggleReviewCard('${id}')">
        <div class="rc-company">
          ${tierIcon} <span>${item.client_company}</span>
          <span class="tier-badge ${item.company_tier}">${item.company_tier}</span>
        </div>
        <div class="rc-meta">
          <span>${item.contact_name}</span>
          <span style="font-family:monospace;font-size:11px">${item.contact_email}</span>
          ${item.hunter_score ? `<span class="hunter-score">🎯 ${item.hunter_score}%</span>` : ''}
        </div>
        <span class="rc-toggle" id="toggle-${id}">▼</span>
      </div>
      <div class="rc-body" id="body-${id}" style="display:none">
        <div class="rc-subject">📧 ${item.email_subject}</div>
        <div class="rc-email-body" id="emailbody-${id}">${item.email_body}</div>
        <div id="edit-area-${id}" style="display:none">
          <input class="edit-input" id="edit-subject-${id}" value="${escHtml(item.email_subject)}" placeholder="Subject"/>
          <textarea class="edit-textarea" id="edit-body-${id}" rows="8">${escHtml(item.email_body)}</textarea>
          <div class="edit-instruction-row">
            <input class="edit-input" id="edit-instr-${id}" placeholder="Or describe AI changes (e.g. 'Make it shorter')" style="margin-bottom:0"/>
            <button class="btn-outline" onclick="applyEdit('${id}','${item.client_key}')">✨ AI Edit</button>
          </div>
        </div>
        <div class="rc-msg" id="rc-msg-${id}" style="display:none"></div>
        <div class="rc-actions">
          <button class="btn-success" onclick="decide('${id}','${item.client_key}','send')">✈️ Send</button>
          <button class="btn-outline" onclick="toggleEdit('${id}')">✏️ Edit</button>
          <button class="btn-danger"  onclick="decide('${id}','${item.client_key}','discard')">🗑️ Discard</button>
        </div>
      </div>
    </div>`;
  });
  container.innerHTML = html;
}

function toggleReviewCard(id) {
  const body = document.getElementById('body-' + id);
  const tog  = document.getElementById('toggle-' + id);
  const open = body.style.display === 'none';
  body.style.display = open ? 'block' : 'none';
  tog.textContent    = open ? '▲' : '▼';
}

function toggleEdit(id) {
  const ea = document.getElementById('edit-area-' + id);
  const eb = document.getElementById('emailbody-' + id);
  const visible = ea.style.display !== 'none';
  ea.style.display = visible ? 'none' : 'block';
  eb.style.display = visible ? 'block' : 'none';
}

async function applyEdit(id, clientKey) {
  const subject     = document.getElementById('edit-subject-' + id).value;
  const body        = document.getElementById('edit-body-' + id).value;
  const instruction = document.getElementById('edit-instr-' + id).value;
  if (!instruction) return;
  try {
    const res  = await fetch(`${API}/jobs/${currentJobId}/decide`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ job_id: currentJobId, client_key: clientKey, decision: 'edit', edit_instruction: instruction }),
    });
    const data = await res.json();
    if (data.email_subject) document.getElementById('edit-subject-' + id).value = data.email_subject;
    if (data.email_body)    document.getElementById('edit-body-' + id).value    = data.email_body;
    showRcMsg(id, '✅ ' + (data.message || 'Updated'));
  } catch { showRcMsg(id, '❌ Edit failed'); }
}

async function decide(id, clientKey, decision) {
  const subjectEl = document.getElementById('edit-subject-' + id);
  const bodyEl    = document.getElementById('edit-body-' + id);
  const payload   = { job_id: currentJobId, client_key: clientKey, decision };
  if (decision === 'send' && subjectEl) {
    payload.new_subject = subjectEl.value;
    payload.new_body    = bodyEl.value;
  }
  try {
    const res  = await fetch(`${API}/jobs/${currentJobId}/decide`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    showRcMsg(id, (decision === 'send' ? '✅ Sent!' : '🗑️ Discarded') + ' — ' + (data.message || ''));
    setTimeout(() => {
      const card = document.getElementById('card-' + id);
      if (card) card.remove();
    }, 1500);
  } catch { showRcMsg(id, '❌ Request failed'); }
}

function showRcMsg(id, msg) {
  const el = document.getElementById('rc-msg-' + id);
  if (el) { el.style.display = 'block'; el.textContent = msg; }
}

/* ══ SINGLE CLIENT ══════════════════════════════════════════ */
async function processSingleClient() {
  const company = document.getElementById('sc-company').value.trim();
  if (!company) { showError('sc-error', 'Company name is required'); return; }
  const btn = document.getElementById('sc-btn');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span> Processing...';
  hideError('sc-error');
  document.getElementById('sc-result').innerHTML = '';

  const payload = {
    client_company:          company,
    context_project_builder: document.getElementById('sc-builder').value,
    context_tool_used:       document.getElementById('sc-tool').value,
    context_industry:        document.getElementById('sc-industry').value,
    context_use_case:        document.getElementById('sc-usecase').value,
    company_tier:            document.getElementById('sc-tier').value,
  };

  try {
    const auto = isOn('tog-sc-auto');
    const res  = await fetch(`${API}/process-client?auto=${auto}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    renderSingleResult(data);
  } catch {
    showError('sc-error', 'API connection failed. Make sure the server is running.');
  }
  btn.disabled = false;
  btn.innerHTML = '✈️ Process Client';
}

function renderSingleResult(data) {
  const box = document.getElementById('sc-result');
  const status = data.status || 'unknown';
  const classMap = { success:'success', skipped:'skipped', failed:'failed', discarded:'discarded', awaiting_human_review:'awaiting' };
  const cls = classMap[status] || 'failed';
  let html = `<div class="result-box ${cls}"><div class="result-status">Status: ${status}</div>`;

  if (status === 'awaiting_human_review') {
    html += `<div class="result-detail">📬 Email drafted — awaiting review</div>`;
    html += `<div class="email-preview-box"><strong>Subject: ${escHtml(data.email_subject||'')}</strong><pre>${escHtml(data.email_body||'')}</pre></div>`;
    html += `<div class="result-detail">Use Job ID <code>${data.job_id}</code> to review via API or the Monitor tab.</div>`;
    // Wire up job monitor
    currentJobId = data.job_id;
  } else if (data.result) {
    const r = data.result;
    html += `<div class="result-detail">📧 To: ${r.Contact_Email}</div>`;
    html += `<div class="result-detail">📊 Score: ${r.Relevancy_Score}/10 — ${r.Our_Matched_Project}</div>`;
    html += `<div class="result-detail">👤 ${r.Contact_Name} (${r.Contact_Title})</div>`;
    if (r.Errors && r.Errors !== 'None') html += `<div class="result-detail" style="color:#ef4444">⚠️ ${r.Errors}</div>`;
  }
  html += '</div>';
  box.innerHTML = html;
}

/* ══ LEDGER ═════════════════════════════════════════════════ */
async function fetchLedger() {
  const body    = document.getElementById('ledger-body');
  const status  = document.getElementById('filter-status')?.value || '';
  const tier    = document.getElementById('filter-tier')?.value   || '';
  body.innerHTML = '<div class="loading-state">Loading ledger…</div>';

  try {
    const params = new URLSearchParams({ limit: 200 });
    if (status) params.set('status', status);
    if (tier)   params.set('tier',   tier);
    const res  = await fetch(`${API}/ledger?${params}`);
    const data = await res.json();
    if (!data.rows || !data.rows.length) {
      body.innerHTML = '<div class="empty-state"><div class="empty-icon">📋</div><div>No records yet. Run a campaign to see results here.</div></div>';
      return;
    }
    renderLedger(data.rows, body);
  } catch {
    body.innerHTML = '<div class="empty-state"><div class="empty-icon">⚠️</div><div>Cannot connect to API. Make sure the server is running.</div></div>';
  }
}

function renderLedger(rows, container) {
  const statusColors = { success:'#22c55e', skipped:'#f59e0b', failed:'#ef4444', discarded:'#6b7280', pending:'#3b82f6' };
  const tierIcon     = { startup:'🌱', 'mid-size':'🏢', enterprise:'🏦' };

  let html = `<div class="ledger-table-wrap"><table class="ledger-table">
    <thead><tr>
      <th>Company</th><th>Tier</th><th>Status</th><th>Score</th>
      <th>Matched Project</th><th>Contact</th><th>Email</th><th>Source</th><th>Sent At</th>
    </tr></thead><tbody>`;

  rows.forEach(r => {
    const sc = statusColors[r.Status] || '#6b7280';
    const ti = tierIcon[r.Company_Tier] || '';
    const sentAt = r.Sent_At ? new Date(r.Sent_At).toLocaleString() : '—';
    html += `<tr>
      <td><strong>${escHtml(r.Client_Company)}</strong></td>
      <td>${ti} ${escHtml(r.Company_Tier)}</td>
      <td><span class="status-pill" style="background:${sc}22;color:${sc}">${r.Status}</span></td>
      <td><span class="score-pill">${r.Relevancy_Score}/10</span></td>
      <td style="max-width:180px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${escHtml(r.Our_Matched_Project)}</td>
      <td>${escHtml(r.Contact_Name)}<br/><span class="sub-text">${escHtml(r.Contact_Title)}</span></td>
      <td class="email-cell">${escHtml(r.Contact_Email)}</td>
      <td><span class="source-tag">${escHtml(r.Email_Source)}</span></td>
      <td class="sub-text">${sentAt}</td>
    </tr>`;
  });
  html += '</tbody></table></div>';
  container.innerHTML = html;
}

/* ══ SETTINGS ═══════════════════════════════════════════════ */
async function loadSettings() {
  const body = document.getElementById('settings-body');
  try {
    const res  = await fetch(API + '/');
    const data = await res.json();
    body.innerHTML = `
      <div class="settings-cards">
        <div class="setting-card"><div class="sc-label">System</div><div class="sc-val">${escHtml(data.system)}</div></div>
        <div class="setting-card"><div class="sc-label">Version</div><div class="sc-val">${escHtml(data.version)}</div></div>
        <div class="setting-card"><div class="sc-label">Mode</div><div class="sc-val">${escHtml(data.mode)}</div></div>
        <div class="setting-card"><div class="sc-label">Hunter Min Score</div><div class="sc-val">${data.hunter_min_score}%</div></div>
        <div class="setting-card"><div class="sc-label">Relevancy Threshold</div><div class="sc-val">${data.relevancy_threshold}/10</div></div>
        <div class="setting-card"><div class="sc-label">Zoho Email</div><div class="sc-val">${data.zoho_configured ? '✅ Configured' : '⚠️ Not configured'}</div></div>
        <div class="setting-card full">
          <div class="sc-label">Our Projects</div>
          ${(data.projects||[]).map(p => `<div class="project-item">🎯 ${escHtml(p)}</div>`).join('')}
        </div>
        <div class="setting-card full">
          <div class="sc-label">API Base URL</div>
          <div class="sc-val" style="font-family:monospace;font-size:13px">${API}</div>
        </div>
      </div>`;
  } catch {
    body.innerHTML = `<div class="error-msg">⚠️ Cannot connect to API at <code>${API}</code>. Make sure the FastAPI server is running.<br/><br/>Run: <code>uvicorn app:app --reload</code></div>`;
  }
}

/* ══ HELPERS ════════════════════════════════════════════════ */
function showError(id, msg) {
  const el = document.getElementById(id);
  if (!el) return;
  el.textContent = '⚠️ ' + msg;
  el.style.display = 'block';
}
function hideError(id) {
  const el = document.getElementById(id);
  if (el) el.style.display = 'none';
}
function escHtml(str) {
  if (!str) return '';
  return String(str).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}