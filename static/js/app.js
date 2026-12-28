const CATEGORIES = [
  "Office Supplies", "Software & Subscriptions", "Travel & Fuel",
  "Meals & Entertainment", "Hardware & Equipment", "Groceries",
  "Professional Services", "Utilities", "Airtime & Communication", "Other",
];
const VAT_STATUS_LABELS = {
  vat_inclusive_standard: "VAT-inclusive (15%)",
  vat_exempt_or_none: "VAT-exempt / none",
  unknown: "Unknown",
};

let SAMPLES = [];
const selectedSamples = new Set();
let currentTransactions = []; // extracted, not yet approved
let ledger = [];

const $ = (id) => document.getElementById(id);

function setStep(n, state) {
  // state: 'active' | 'done'
  document.querySelectorAll('#stepList li').forEach(li => {
    const s = Number(li.dataset.step);
    if (s < n) li.classList.add('done'), li.classList.remove('active');
    else if (s === n) { li.classList.add('active'); li.classList.remove('done'); }
    else { li.classList.remove('active', 'done'); }
  });
}

function money(n) {
  if (n === null || n === undefined || isNaN(n)) return '—';
  return 'R ' + Number(n).toLocaleString('en-ZA', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function computeVat(total, vatStatus) {
  if (vatStatus !== 'vat_inclusive_standard' || typeof total !== 'number') return [null, null];
  const vat = Math.round((total * 15 / 115) * 100) / 100;
  const excl = Math.round((total - vat) * 100) / 100;
  return [vat, excl];
}

function setModelStatus(ok) {
  $('modelDot').classList.toggle('err', !ok);
}

// ---------------- samples ----------------

async function loadSamples() {
  const res = await fetch('/api/samples');
  SAMPLES = await res.json();
  const grid = $('sampleGrid');
  grid.innerHTML = '';
  SAMPLES.forEach(s => {
    const label = document.createElement('label');
    label.className = 'sample-chip';
    label.innerHTML = `<input type="checkbox" data-id="${s.id}"> <span>${s.label}</span>`;
    label.querySelector('input').addEventListener('change', (e) => {
      if (e.target.checked) selectedSamples.add(s.id); else selectedSamples.delete(s.id);
      label.classList.toggle('checked', e.target.checked);
      rebuildTextarea();
    });
    grid.appendChild(label);
  });
}

function rebuildTextarea() {
  const blocks = SAMPLES.filter(s => selectedSamples.has(s.id)).map(s => s.raw_text);
  $('rawText').value = blocks.join('\n\n---\n\n');
}

// ---------------- step 1-2: analyze ----------------

$('clearBtn').addEventListener('click', () => {
  selectedSamples.clear();
  document.querySelectorAll('.sample-chip input').forEach(i => { i.checked = false; i.closest('.sample-chip').classList.remove('checked'); });
  $('rawText').value = '';
});

$('analyzeBtn').addEventListener('click', analyze);

async function analyze() {
  const rawText = $('rawText').value.trim();
  const statusEl = $('intakeStatus');
  if (!rawText) {
    statusEl.className = 'status error';
    statusEl.textContent = 'Paste or select at least one record first.';
    return;
  }
  setStep(2, 'active');
  statusEl.className = 'status loading';
  statusEl.textContent = 'Sending to local model for analysis';
  $('analyzeBtn').disabled = true;

  try {
    const res = await fetch('/api/extract', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ raw_text: rawText }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'Analysis failed.');

    setModelStatus(true);
    statusEl.className = 'status';
    statusEl.textContent = '';
    currentTransactions = data.transactions;
    $('reasoningSummary').textContent = data.reasoning_summary || '';
    renderTransactions();
    $('resultsCard').hidden = false;
    $('resultsCard').scrollIntoView({ behavior: 'smooth', block: 'start' });
    setStep(3, 'active');
  } catch (err) {
    setModelStatus(false);
    statusEl.className = 'status error';
    statusEl.textContent = err.message + ' — check that `ollama serve` is running and the model is pulled, then try again.';
    setStep(1, 'active');
  } finally {
    $('analyzeBtn').disabled = false;
  }
}

// ---------------- step 3-5: review & approve ----------------

function renderTransactions() {
  const list = $('txnList');
  list.innerHTML = '';
  currentTransactions.forEach((t, idx) => list.appendChild(renderTxnCard(t, idx)));
}

function renderTxnCard(t, idx) {
  const div = document.createElement('div');
  div.className = 'txn-card ' + (t.validation_status === 'requires_review' ? 'review' : 'ok');
  div.dataset.idx = idx;

  const catOptions = CATEGORIES.map(c => `<option value="${c}" ${c === t.expense_category ? 'selected' : ''}>${c}</option>`).join('');
  const vatOptions = Object.entries(VAT_STATUS_LABELS).map(([k, v]) => `<option value="${k}" ${k === t.vat_status ? 'selected' : ''}>${v}</option>`).join('');

  div.innerHTML = `
    <div class="txn-head">
      <div style="display:flex; gap:8px; flex-wrap:wrap;">
        <span class="badge ${t.validation_status === 'ok' ? 'ok' : 'review'}">${t.validation_status === 'ok' ? 'Looks good' : 'Needs review'}</span>
        <span class="badge conf-${t.confidence}">${t.confidence} confidence</span>
      </div>
    </div>
    <div class="txn-fields">
      <div class="field"><label>Merchant</label><input type="text" data-f="merchant" value="${t.merchant ?? ''}" placeholder="—"></div>
      <div class="field"><label>Date</label><input type="text" data-f="date" value="${t.date ?? ''}" placeholder="—"></div>
      <div class="field"><label>Total (ZAR)</label><input type="number" step="0.01" data-f="total" value="${t.total ?? ''}" placeholder="—"></div>
      <div class="field"><label>Category</label><select data-f="expense_category">${catOptions}</select></div>
      <div class="field"><label>VAT status</label><select data-f="vat_status">${vatOptions}</select></div>
    </div>
    ${t.issues.length ? `<ul class="issues">${t.issues.map(i => `<li>${i}</li>`).join('')}</ul>` : ''}
    <div class="vat-box" data-vatbox></div>
    <div class="txn-actions">
      <button class="btn ghost small" data-act="dismiss">Dismiss</button>
      <button class="btn primary small" data-act="approve" ${t.total === null ? 'disabled title="Fix the total before approving"' : ''}>Approve to ledger →</button>
    </div>
  `;

  const updateVatBox = () => {
    const [vat, excl] = computeVat(t.total, t.vat_status);
    t.vat_amount = vat; t.vat_excl_amount = excl;
    div.querySelector('[data-vatbox]').innerHTML = vat === null
      ? `<span>No VAT applied — status: <strong>${VAT_STATUS_LABELS[t.vat_status]}</strong></span>`
      : `<span>Excl. VAT: <strong>${money(excl)}</strong></span><span>VAT (15%): <strong>${money(vat)}</strong></span><span>Total: <strong>${money(t.total)}</strong><span class="vat-tag">deterministic</span></span>`;
  };
  updateVatBox();

  div.querySelectorAll('[data-f]').forEach(input => {
    input.addEventListener('input', () => {
      const field = input.dataset.f;
      let val = input.value;
      if (field === 'total') val = val === '' ? null : Number(val);
      t[field] = val;
      if (field === 'total' || field === 'vat_status') updateVatBox();
      const approveBtn = div.querySelector('[data-act="approve"]');
      approveBtn.disabled = t.total === null;
    });
  });

  div.querySelector('[data-act="dismiss"]').addEventListener('click', () => {
    div.remove();
  });

  div.querySelector('[data-act="approve"]').addEventListener('click', () => approveTxn(t, div));

  return div;
}

async function approveTxn(t, cardEl) {
  const res = await fetch('/api/ledger/add', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ transaction: t }),
  });
  const data = await res.json();
  if (!res.ok) { alert(data.error || 'Could not approve this transaction.'); return; }
  ledger = data.ledger;

  const stamp = document.createElement('div');
  stamp.className = 'stamp';
  stamp.textContent = 'Approved';
  cardEl.appendChild(stamp);
  cardEl.classList.add('approved');
  cardEl.classList.remove('review');
  cardEl.querySelector('[data-act="approve"]').disabled = true;
  cardEl.querySelector('[data-act="approve"]').textContent = 'Added to ledger';

  renderLedger();
  $('ledgerCard').hidden = false;
  setStep(5, 'active');
}

// ---------------- step 5-6: ledger ----------------

function renderLedger() {
  const body = $('ledgerBody');
  body.innerHTML = '';
  let total = 0;
  ledger.forEach(t => {
    total += t.total || 0;
    const tr = document.createElement('tr');
    tr.id = 'ledger-' + t.id;
    tr.className = 'flash';
    tr.innerHTML = `<td>${t.merchant ?? '—'}</td><td>${t.date ?? '—'}</td><td>${t.expense_category}</td>
      <td>${money(t.total)}</td><td>${t.vat_amount !== null ? money(t.vat_amount) : '—'}</td>
      <td style="font-size:11px; color:var(--ink-soft);">#${t.id}</td>`;
    body.appendChild(tr);
  });
  $('ledgerTotal').textContent = money(total);
}

$('clearLedgerBtn').addEventListener('click', async () => {
  await fetch('/api/ledger/clear', { method: 'POST' });
  ledger = [];
  renderLedger();
  $('insightsCard').hidden = true;
});

$('insightsBtn').addEventListener('click', runInsights);

async function runInsights() {
  const statusEl = $('ledgerStatus');
  statusEl.className = 'status loading';
  statusEl.textContent = 'Analyzing ledger for anomalies and patterns';
  $('insightsBtn').disabled = true;
  setStep(6, 'active');

  try {
    const res = await fetch('/api/insights', { method: 'POST' });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'Could not generate insights.');
    setModelStatus(true);
    statusEl.className = 'status';
    statusEl.textContent = '';
    renderInsights(data.insights);
    $('insightsCard').hidden = false;
    $('insightsCard').scrollIntoView({ behavior: 'smooth', block: 'start' });
    setStep(7, 'active');
  } catch (err) {
    setModelStatus(false);
    statusEl.className = 'status error';
    statusEl.textContent = err.message;
  } finally {
    $('insightsBtn').disabled = false;
  }
}

function renderInsights(insights) {
  const list = $('insightsList');
  list.innerHTML = '';
  if (!insights.length) {
    list.innerHTML = '<p class="empty-note">No anomalies or patterns detected in the current ledger.</p>';
    return;
  }
  insights.forEach(ins => {
    const div = document.createElement('div');
    div.className = 'insight-card type-' + ins.type;
    div.innerHTML = `
      <div class="insight-head">
        <span class="insight-type">${ins.type.replace('_', ' ')}</span>
        <span class="badge conf-${ins.confidence}">${ins.confidence} confidence</span>
      </div>
      <p class="insight-summary">${ins.summary}</p>
      <div class="evidence-tags">${ins.evidence_transaction_ids.map(id => `<span class="evidence-tag" data-jump="${id}">#${id}</span>`).join('')}</div>
    `;
    div.querySelectorAll('[data-jump]').forEach(tag => {
      tag.addEventListener('click', () => {
        const row = document.getElementById('ledger-' + tag.dataset.jump);
        if (row) {
          row.scrollIntoView({ behavior: 'smooth', block: 'center' });
          row.classList.remove('flash'); void row.offsetWidth; row.classList.add('flash');
        }
      });
    });
    list.appendChild(div);
  });
}

loadSamples();
