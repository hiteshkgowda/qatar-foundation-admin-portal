'use strict';

// ── DOM refs ───────────────────────────────────────────────────────────────────
const promptInput     = document.getElementById('promptInput');
const generateBtn     = document.getElementById('generateBtn');
const costMode        = document.getElementById('costMode');
const pipelineSection = document.getElementById('pipelineSection');
const outputSection   = document.getElementById('outputSection');
const errorSection    = document.getElementById('errorSection');
const totalTimer      = document.getElementById('totalTimer');
const statsModal      = document.getElementById('statsModal');
const statsBtn        = document.getElementById('statsBtn');
const buildAgainBtn   = document.getElementById('buildAgainBtn');
const mainCopy        = document.getElementById('mainCopy');

let timerInterval = null;
let timerStart    = null;
let currentResult = {};

// ── Example chips ──────────────────────────────────────────────────────────────
document.querySelectorAll('.chip').forEach(c => {
  c.addEventListener('click', () => { promptInput.value = c.dataset.prompt; promptInput.focus(); });
});

// ── Tabs ───────────────────────────────────────────────────────────────────────
document.querySelectorAll('.otab').forEach(tab => {
  tab.addEventListener('click', () => {
    document.querySelectorAll('.otab').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.otab-panel').forEach(p => p.classList.remove('active'));
    tab.classList.add('active');
    document.getElementById('tab-' + tab.dataset.tab).classList.add('active');
  });
});

// ── Copy main JSON ─────────────────────────────────────────────────────────────
mainCopy.addEventListener('click', () => {
  const el = document.getElementById('jsonConfig');
  if (!el) return;
  navigator.clipboard.writeText(el.textContent).then(() => {
    mainCopy.textContent = '✓ Copied!';
    mainCopy.classList.add('copied');
    setTimeout(() => { mainCopy.textContent = 'Copy JSON'; mainCopy.classList.remove('copied'); }, 2000);
  });
});

// ── Build again ────────────────────────────────────────────────────────────────
buildAgainBtn.addEventListener('click', () => {
  outputSection.classList.add('hidden');
  errorSection.classList.add('hidden');
  pipelineSection.classList.add('hidden');
  promptInput.value = '';
  promptInput.focus();
  window.scrollTo({ top: 0, behavior: 'smooth' });
});

// ── Stats modal ────────────────────────────────────────────────────────────────
statsBtn.addEventListener('click', loadStats);
document.getElementById('modalClose').addEventListener('click', () => statsModal.classList.add('hidden'));
document.getElementById('modalOverlay').addEventListener('click', () => statsModal.classList.add('hidden'));

async function loadStats() {
  statsModal.classList.remove('hidden');
  document.getElementById('statsContent').innerHTML = '<div style="text-align:center;color:var(--gray);padding:20px">Loading…</div>';
  const data = await fetch('/api/stats').then(r => r.json());
  if (!data.total_runs) {
    document.getElementById('statsContent').innerHTML = '<div style="color:var(--gray)">No runs yet — generate an app first.</div>';
    return;
  }
  const rows = [
    ['Total runs', data.total_runs],
    ['Success rate', data.success_rate + '%'],
    ['Validation pass rate', data.validation_pass_rate + '%'],
    ['Avg latency', data.avg_latency_s + 's'],
    ['Avg repairs / run', data.avg_repairs_per_run],
    ['Total cost (est.)', '$' + data.total_cost_usd],
    ['Real prompts', `${data.real_prompts?.count || 0} (${data.real_prompts?.success_rate || 0}% pass)`],
    ['Edge cases', `${data.edge_prompts?.count || 0} (${data.edge_prompts?.success_rate || 0}% pass)`],
  ];
  document.getElementById('statsContent').innerHTML = rows.map(([l, v]) =>
    `<div class="stat-row"><span class="stat-label">${l}</span><span class="stat-val">${v}</span></div>`
  ).join('');
}

// ── JSON highlight ─────────────────────────────────────────────────────────────
function highlight(obj) {
  const s = typeof obj === 'string' ? obj : JSON.stringify(obj, null, 2);
  return s
    .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')
    .replace(/("(\\u[0-9a-fA-F]{4}|\\[^u]|[^\\"])*"(\s*:)?|\b(true|false|null)\b|-?\d+(?:\.\d*)?(?:[eE][+\-]?\d+)?)/g, m => {
      if (/^"/.test(m)) return /:$/.test(m) ? `<span class="jk">${m}</span>` : `<span class="js">${m}</span>`;
      if (/true|false/.test(m)) return `<span class="jb">${m}</span>`;
      if (/null/.test(m)) return `<span class="jz">${m}</span>`;
      return `<span class="jn">${m}</span>`;
    });
}
function setCode(id, obj) {
  const el = document.getElementById(id);
  if (el) el.innerHTML = highlight(obj);
}

// ── Pipeline stage helpers ────────────────────────────────────────────────────
function resetStages() {
  ['intent','design','schema','validate','refine','runtime'].forEach(s => {
    const el = document.getElementById('stage-' + s);
    if (!el) return;
    el.className = 'stage-card';
    el.querySelector('.stage-status-text').textContent = 'waiting...';
  });
}
function setStage(name, state, text) {
  const el = document.getElementById('stage-' + name);
  if (!el) return;
  el.className = 'stage-card ' + state;
  el.querySelector('.stage-status-text').textContent = text || state;
}

// ── Timer ──────────────────────────────────────────────────────────────────────
function startTimer() {
  timerStart = Date.now();
  timerInterval = setInterval(() => {
    totalTimer.textContent = ((Date.now() - timerStart) / 1000).toFixed(1) + 's';
  }, 100);
}
function stopTimer() { clearInterval(timerInterval); }

// ── Generate ───────────────────────────────────────────────────────────────────
generateBtn.addEventListener('click', generate);
promptInput.addEventListener('keydown', e => {
  if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') generate();
});

async function generate() {
  const prompt = promptInput.value.trim();
  if (!prompt) { promptInput.focus(); return; }

  generateBtn.disabled = true;
  generateBtn.querySelector('span') ? generateBtn.querySelector('span').textContent = 'Generating…' : null;
  generateBtn.innerHTML = 'Compiling… <svg viewBox="0 0 20 20" fill="currentColor" width="16" height="16"><path fill-rule="evenodd" d="M10.293 3.293a1 1 0 011.414 0l6 6a1 1 0 010 1.414l-6 6a1 1 0 01-1.414-1.414L14.586 11H3a1 1 0 110-2h11.586l-4.293-4.293a1 1 0 010-1.414z" clip-rule="evenodd"/></svg>';

  outputSection.classList.add('hidden');
  errorSection.classList.add('hidden');
  pipelineSection.classList.remove('hidden');
  pipelineSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
  resetStages();
  startTimer();
  currentResult = {};

  try {
    const res = await fetch('/api/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ prompt, cost_mode: costMode.value })
    });

    const reader = res.body.getReader();
    const dec = new TextDecoder();
    let buf = '';

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      const chunks = buf.split('\n\n');
      buf = chunks.pop();
      for (const chunk of chunks) {
        if (!chunk.trim()) continue;
        let evtType = '', evtData = '';
        for (const line of chunk.split('\n')) {
          if (line.startsWith('event: ')) evtType = line.slice(7);
          if (line.startsWith('data: '))  evtData = line.slice(6);
        }
        if (evtType && evtData) {
          try { onEvent(evtType, JSON.parse(evtData)); } catch {}
        }
      }
    }
  } catch(e) {
    showError('Connection error: ' + e.message);
  } finally {
    stopTimer();
    generateBtn.disabled = false;
    generateBtn.innerHTML = 'Generate app <svg viewBox="0 0 20 20" fill="currentColor" width="16" height="16"><path fill-rule="evenodd" d="M10.293 3.293a1 1 0 011.414 0l6 6a1 1 0 010 1.414l-6 6a1 1 0 01-1.414-1.414L14.586 11H3a1 1 0 110-2h11.586l-4.293-4.293a1 1 0 010-1.414z" clip-rule="evenodd"/></svg>';
  }
}

// ── Event handler ─────────────────────────────────────────────────────────────
function onEvent(type, data) {
  switch (type) {
    case 'stage_start':
      setStage(data.stage, 'running', data.message?.slice(0, 35) + '…');
      break;

    case 'stage_complete': {
      const lat = data.meta?.latency_s;
      setStage(data.stage, 'done', lat ? '✓ ' + lat.toFixed(1) + 's' : '✓ done');
      if (data.stage === 'intent') { currentResult.intent = data.data; setCode('jsonIntent', data.data); }
      if (data.stage === 'design') { currentResult.design = data.data; setCode('jsonDesign', data.data); }
      if (data.stage === 'schema') {
        currentResult.schemas = data.data;
        setCode('jsonDb',  data.data.db_schema  || {});
        setCode('jsonApi', data.data.api_schema  || {});
        setCode('jsonAuth', { auth_schema: data.data.auth_schema, business_logic: data.data.business_logic });
      }
      if (data.stage === 'refine') {
        currentResult.repairs = data.repairs || [];
        appendRepairs(data.repairs || [], data.unresolvable || []);
      }
      break;
    }

    case 'validation_result':
      setStage('validate', 'done', data.summary.passed ? '✓ Clean' : `${data.summary.errors} error(s)`);
      currentResult.validation = data;
      renderValidation(data);
      break;

    case 'execution_result':
      setStage('runtime', 'done', data.report.executable ? '✓ Executable' : 'Issues');
      renderExecution(data.report);
      break;

    case 'done':
      currentResult.final = data;
      setCode('jsonConfig', data.config || {});
      renderSummary(data);
      renderCallout(data);
      outputSection.classList.remove('hidden');
      outputSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
      break;

    case 'error':
      showError(data.message + (data.traceback ? '\n\n' + data.traceback : ''));
      ['intent','design','schema','validate','refine','runtime'].forEach(s => {
        const el = document.getElementById('stage-' + s);
        if (el?.classList.contains('running')) setStage(s, 'error', 'failed');
      });
      break;
  }
}

// ── Render helpers ─────────────────────────────────────────────────────────────
function renderSummary(data) {
  const intent = currentResult.intent || {};
  const config  = data.config || {};
  const db  = config.db_schema  || {};
  const api = config.api_schema || {};

  const cards = [
    { label: 'App Type',      value: (intent.app_type || '—').toUpperCase(), cls: 'blue' },
    { label: 'DB Tables',     value: (db.tables  || []).length, cls: 'blue', sub: 'entities' },
    { label: 'API Endpoints', value: (api.endpoints || []).length, cls: 'blue', sub: 'routes' },
    { label: 'Roles',         value: (intent.roles || []).length, cls: 'blue', sub: (intent.roles || []).join(', ').slice(0, 28) },
    { label: 'Repairs Made',  value: data.repairs_made || 0, cls: data.repairs_made > 0 ? 'orange' : 'green' },
    { label: 'Total Time',    value: data.total_latency_s + 's', cls: 'blue' },
    { label: 'Validation',    value: data.validation?.passed !== false ? '✓ Pass' : '⚠ Issues', cls: data.validation?.passed !== false ? 'green' : 'orange' },
    { label: 'Executable',    value: data.execution?.executable ? '✓ Yes' : '✗ No', cls: data.execution?.executable ? 'green' : 'orange' },
  ];

  document.getElementById('summaryRow').innerHTML = cards.map(c =>
    `<div class="sum-card">
      <div class="sum-label">${c.label}</div>
      <div class="sum-value ${c.cls}">${c.value}</div>
      ${c.sub ? `<div class="sum-sub">${c.sub}</div>` : ''}
    </div>`
  ).join('');
}

function renderCallout(data) {
  const box = document.getElementById('calloutBox');
  const assumptions = data.assumptions || [];
  const ambiguities = data.ambiguities || [];
  if (!assumptions.length && !ambiguities.length) { box.classList.add('hidden'); return; }
  let html = '';
  if (ambiguities.length) {
    html += `<div class="callout-title">⚠ Ambiguities detected (${ambiguities.length})</div>`;
    html += ambiguities.map(a => `• ${a}`).join('<br>');
  }
  if (assumptions.length) {
    if (ambiguities.length) html += '<br><br>';
    html += `<div class="callout-title" style="margin-top:0">Assumptions made (${assumptions.length})</div>`;
    html += assumptions.map(a => `• ${a}`).join('<br>');
  }
  box.innerHTML = html;
  box.classList.remove('hidden');
}

function renderValidation(data) {
  const { summary, issues } = data;
  const el = document.getElementById('valContent');
  let html = '<div class="val-header">';
  html += `<span class="badge ${summary.passed ? 'badge-pass' : 'badge-fail'}">${summary.passed ? '✓ All checks passed' : `✗ ${summary.errors} error(s)`}</span>`;
  if (summary.warnings > 0) html += `<span class="badge badge-warn">${summary.warnings} warning(s)</span>`;
  html += `<span class="badge badge-info">${summary.total} checks total</span>`;
  html += '</div>';
  if (issues?.length) {
    html += '<div class="issue-list">';
    issues.forEach(i => {
      html += `<div class="issue-item ${i.severity === 'warning' ? 'warning' : ''}">
        <div class="issue-code">${i.issue_id} · ${i.layer}</div>
        <div class="issue-msg">${i.message}</div>
        <div class="issue-path">${i.path}</div>
      </div>`;
    });
    html += '</div>';
  } else {
    html += '<div style="color:var(--green);font-weight:500;margin-bottom:16px">No consistency issues found across all layers.</div>';
  }
  el.innerHTML = html;
}

function appendRepairs(repairs, unresolvable) {
  const el = document.getElementById('valContent');
  if (!el || !repairs.length) return;
  let html = `<div class="badge badge-info" style="margin-bottom:12px;display:inline-block">${repairs.length} repair(s) applied</div>`;
  html += '<div class="repair-list">';
  repairs.forEach(r => {
    html += `<div class="repair-item">
      <div class="repair-label">✓ ${r.issue_id} fixed — ${r.layer}</div>
      <div class="repair-text">${r.explanation}</div>
    </div>`;
  });
  if (unresolvable?.length) {
    html += `<div class="badge badge-warn" style="margin-top:8px;display:inline-block">Unresolved: ${unresolvable.join(', ')}</div>`;
  }
  html += '</div>';
  el.innerHTML += html;
}

function renderExecution(report) {
  const el = document.getElementById('execContent');
  const ddl   = report.ddl          || {};
  const flask = report.flask_routes  || {};
  const tpl   = report.templates     || {};
  let html = '<div class="exec-grid">';
  [
    { label: 'SQL DDL',        status: ddl.status,   detail: ddl.error   || 'CREATE TABLE statements ready' },
    { label: 'Flask Routes',   status: flask.status, detail: flask.error || `${flask.route_count || 0} routes generated` },
    { label: 'HTML Templates', status: tpl.status,   detail: tpl.error   || `${tpl.page_count   || 0} pages generated` },
  ].forEach(c => {
    const ok = c.status === 'ok';
    html += `<div class="exec-card">
      <div class="exec-card-label">${c.label}</div>
      <div class="exec-card-status ${ok ? 'ok' : 'err'}">${ok ? '✓ OK' : '✗ Error'}</div>
      <div class="exec-detail">${c.detail}</div>
    </div>`;
  });
  html += '</div>';
  html += `<div class="exec-result-box ${report.executable ? 'ok' : 'err'}">
    ${report.executable
      ? '✓ Config is fully executable — DDL, Flask routes, and HTML templates all generated. Run <code>python runtime_sim.py config.json</code> to write the app to disk.'
      : '✗ Execution gaps detected — see errors above.'
    }
  </div>`;
  el.innerHTML = html;
}

function showError(msg) {
  errorSection.classList.remove('hidden');
  pipelineSection.classList.add('hidden');
  document.getElementById('errorMsg').textContent = msg;
  errorSection.scrollIntoView({ behavior: 'smooth' });
}

// ── Health check on load ───────────────────────────────────────────────────────
(async () => {
  try {
    const data = await fetch('/api/health').then(r => r.json());
    const badge = document.getElementById('providerBadge');
    if (data.api_key_configured) {
      badge.textContent = `${data.provider === 'groq' ? '🟢' : '🔵'} ${data.provider} · ${data.free ? 'Free' : 'Paid'}`;
      badge.classList.remove('hidden');
    } else {
      const warn = document.createElement('div');
      warn.style.cssText = 'background:#FFFBEE;border:1px solid #FFD97D;color:#7A5C00;padding:10px 20px;text-align:center;font-size:13px;font-weight:500';
      warn.textContent = '⚠ No API key set. Restart server with GROQ_API_KEY=... or ANTHROPIC_API_KEY=...';
      document.querySelector('nav').after(warn);
    }
  } catch {}
})();
