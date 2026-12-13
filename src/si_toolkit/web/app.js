/* si_toolkit 桌面应用——前端逻辑（原生 JS，无需构建） */
'use strict';

const state = { curve: null, style: 'curve', libKind: 'histogram', curves: [] };

const $ = (id) => document.getElementById(id);
const api = async (path, opts) => {
  const r = await fetch(path, opts);
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(body.error || r.statusText);
  return body;
};
const pct = (v, d = 1) => (100 * v).toFixed(d) + '%';
const num = (v, d = 4) => (v === null || v === undefined)
  ? '&mdash;' : Number(v).toFixed(d);

/* --------------------------------------------------------------- tabs */
function activateTab(name) {
  const btn = document.querySelector(`.tab[data-tab="${name}"]`);
  if (!btn) return;
  document.querySelectorAll('.tab').forEach((b) => b.classList.remove('active'));
  document.querySelectorAll('.panel').forEach((p) => p.classList.remove('active'));
  btn.classList.add('active');
  $(name).classList.add('active');
  if (name === 'library' && !state.libLoaded) loadLibrary();
  if (name === 'theorems' && !state.checksLoaded) loadChecks();
}
document.querySelectorAll('.tab').forEach((btn) => {
  btn.addEventListener('click', () => {
    activateTab(btn.dataset.tab);
    history.replaceState(null, '', '#' + btn.dataset.tab);
  });
});

/* -------------------------------------------------------------- studio */
async function loadCurves() {
  const data = await api('/api/curves');
  state.curves = data.curves;
  const sel = $('curve-select');
  data.groups && Object.entries(data.groups).forEach(([group, ids]) => {
    const opt = document.createElement('optgroup');
    opt.label = group;
    ids.forEach((id) => {
      const c = data.curves.find((k) => k.curve_id === id);
      if (!c) return;
      const o = document.createElement('option');
      o.value = id;
      o.textContent = `${c.label}  (${c.n_knots} pts)`;
      opt.appendChild(o);
    });
    sel.appendChild(opt);
  });
  if (data.curves.length) {
    sel.value = data.curves[0].curve_id;
  }
  sel.addEventListener('change', () =>
    setStatus('Curve selected. Click Calculate to compute.'));
  $('curve-title').textContent = 'Select a curve and click Calculate';
  $('curve-meta').textContent = '';
}

async function showCurve(id) {
  const d = await api('/api/curve/' + encodeURIComponent(id));
  state.curve = d;
  const c = d.curve;
  $('curve-title').textContent = c.label;
  $('curve-meta').innerHTML =
    `${c.species ? c.species + ' &middot; ' : ''}${c.variable}` +
    `${c.unit && c.unit !== '-' ? ' [' + c.unit + ']' : ''} &middot; ` +
    `${c.n_knots} control points` +
    `${c.canonical ? ' &middot; <b>canonical six-point form</b>' : ''}` +
    (c.note ? `<br>${c.note}` : '');
  $('curve-source').textContent = 'Source: ' + c.source;
  setFigure(state.style);
  renderAudit(d);
}

/* ------------------------------------------------------------ calculate */
function setStatus(message, isError) {
  const el = $('calc-status');
  el.textContent = message;
  el.classList.toggle('hidden', !message);
  el.classList.toggle('error', !!isError);
}

async function calculate() {
  const id = $('curve-select').value;
  if (!id) { setStatus('Select a curve first.', true); return; }
  const btn = $('btn-calculate');
  btn.disabled = true;
  setStatus('Calculating\u2026');
  $('calc-status').classList.add('busy');
  try {
    await showCurve(id);
    setStatus('Done.');
    setTimeout(() => setStatus(''), 1500);
  } catch (err) {
    setStatus('Calculation failed: ' + err.message, true);
  } finally {
    $('calc-status').classList.remove('busy');
    btn.disabled = false;
  }
}
$('btn-calculate').addEventListener('click', calculate);

function setFigure(style) {
  state.style = style;
  document.querySelectorAll('.fswitch').forEach((b) =>
    b.classList.toggle('active', b.dataset.style === style));
  if (state.curve) $('curve-figure').src = state.curve.figures[style];
}
document.querySelectorAll('.fswitch').forEach((b) =>
  b.addEventListener('click', () => setFigure(b.dataset.style)));

function renderAudit(d) {
  const g = d.audit.grid, e = d.audit.exact;
  const rows = [
    ['band width, linear  $w_T$', num(g.band_T, 4)],
    ['band width, smoothed  $w_P$', num(g.band_P, 4)],
    ['contraction (grid)', pct(g.contraction, 2)],
    ['contraction (exact)', pct(e.contraction, 2)],
    ['max point-wise deviation', num(g.max_diff, 4)],
    ['branches', g.n_branch],
    ['knots / canonical', `${g.n_knots} / ${g.canonical ? 'yes' : 'no'}`],
  ];
  $('audit-table').innerHTML = rows.map(([k, v]) =>
    `<tr><td>${k}</td><td>${v}</td></tr>`).join('');
  $('branch-table').innerHTML =
    '<tr><th>#</th><th class="num">span</th><th class="num">$w_T$</th>' +
    '<th class="num">$w_P$</th><th class="num">contraction</th>' +
    '<th class="num">$\\Delta_{0.2}$/span</th><th class="num">$\\Delta_{0.8}$/span</th></tr>' +
    d.audit.branches.map((b, i) =>
      `<tr><td>${i + 1}</td><td class="num">${num(b.span, 3)}</td>` +
      `<td class="num">${num(b.w_T, 3)}</td><td class="num">${num(b.w_P, 3)}</td>` +
      `<td class="num">${pct(b.contraction, 2)}</td>` +
      `<td class="num">${b.shifts_norm['0.2'] !== undefined ? pct(b.shifts_norm['0.2'], 1) : '&mdash;'}</td>` +
      `<td class="num">${b.shifts_norm['0.8'] !== undefined ? pct(b.shifts_norm['0.8'], 1) : '&mdash;'}</td></tr>`
    ).join('');
}

/* custom curve */
$('btn-audit-custom').addEventListener('click', () =>
  $('custom-box').classList.toggle('hidden'));
$('btn-run-custom').addEventListener('click', async () => {
  const lines = $('custom-input').value.trim().split('\n')
    .map((l) => l.trim()).filter(Boolean);
  const pts = lines.map((l) => l.split(/[,;\s]+/).map(Number));
  if (pts.some((p) => p.length !== 2 || p.some(Number.isNaN)))
    { alert('Every line must be "x,y" with numbers.'); return; }
  const body = {
    id: 'custom', x: pts.map((p) => p[0]), y: pts.map((p) => p[1]),
    method: $('custom-method').value,
  };
  const dom = $('custom-domain').value.trim();
  if (dom) { const [a, b] = dom.split(',').map(Number); body.domain = [a, b]; }
  try {
    const d = await api('/api/audit', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    const a = d.audit;
    let out = `knots ${d.n_knots}   branches ${a.n_branch}   canonical ${d.canonical}\n` +
      `band width  ${a.band_T.toFixed(4)} -> ${a.band_P.toFixed(4)}\n` +
      `contraction ${(100 * a.contraction).toFixed(2)}%   ` +
      `max |delta| ${a.max_diff.toFixed(4)}`;
    if (d.domain_shares) {
      out += `\ndomain shares  linear ${(100 * d.domain_shares.band_linear).toFixed(2)}%` +
        `  smoothed ${(100 * d.domain_shares.band_smoothed).toFixed(2)}%` +
        `\ntransition share of domain ${(100 * d.transition_share).toFixed(2)}%`;
    }
    const pre = $('custom-output');
    pre.textContent = out;
    pre.classList.remove('hidden');
    if (d.figure) {
      $('curve-figure').src = d.figure;
      $('curve-title').textContent = 'Custom curve';
      $('curve-meta').textContent = 'user input, this session';
      $('curve-source').textContent = '';
    }
  } catch (err) { alert('Audit failed: ' + err.message); }
});

/* ------------------------------------------------------------- library */
async function loadLibrary() {
  state.libLoaded = true;
  const s = await api('/api/library/summary');
  const rows = [
    ['curves audited', s.n],
    ['models / species / ecosystems',
      `${s.n_models} / ${s.n_species} / ${s.n_ecosystems}`],
    ['median contraction', pct(s.median, 1)],
    ['interquartile range', `${pct(s.iqr[0], 1)} &ndash; ${pct(s.iqr[1], 1)}`],
    ['curves above 29.1%', `${s.n_above_canonical} (${pct(s.n_above_canonical / s.n, 1)})`],
    ['curves that widen', `${s.n_widen} (${pct(s.n_widen / s.n, 1)})`],
    ['no measurable change', `${s.n_zero} (${pct(s.n_zero / s.n, 1)})`],
    ['maximum contraction', `${pct(s.max, 1)} &mdash; ${s.argmax.species || s.argmax.model}`],
    ['canonical six-point curves',
      `${s.canonical.n} (${pct(s.canonical.contraction_min, 1)}&ndash;${pct(s.canonical.contraction_max, 1)})`],
    ['max deviation (median / max)',
      `${num(s.max_diff.median, 4)} / ${num(s.max_diff.max, 4)}`],
  ];
  $('lib-summary').innerHTML = rows.map(([k, v]) =>
    `<tr><td>${k}</td><td>${v}</td></tr>`).join('');
  setLibFigure(state.libKind);
  queryLibrary();
}

function setLibFigure(kind) {
  state.libKind = kind;
  document.querySelectorAll('.lswitch').forEach((b) =>
    b.classList.toggle('active', b.dataset.kind === kind));
  $('lib-figure').src = `/api/figure/library?kind=${kind}`;
}
document.querySelectorAll('.lswitch').forEach((b) =>
  b.addEventListener('click', () => setLibFigure(b.dataset.kind)));

async function queryLibrary() {
  const p = new URLSearchParams();
  const add = (id, key) => {
    const v = $(id).value.trim();
    if (v) p.set(key, v);
  };
  add('q-species', 'species'); add('q-model', 'model');
  add('q-knots', 'knots'); add('q-min', 'min_contraction');
  add('q-max', 'max_contraction');
  p.set('limit', '200');
  const d = await api('/api/library/query?' + p.toString());
  $('lib-count').textContent =
    `${d.total} curve${d.total === 1 ? '' : 's'} match` +
    (d.total > d.rows.length ? ` (showing top ${d.rows.length} by contraction)` : '');
  $('lib-table').innerHTML =
    '<tr><th>model</th><th>variable</th><th>species</th>' +
    '<th class="num">knots</th><th class="num">contraction</th><th class="num">max |&delta;|</th></tr>' +
    d.rows.map((r) =>
      `<tr><td>${r.model}</td><td>${r.variable}</td><td>${r.species || ''}</td>` +
      `<td class="num">${r.n_knots}</td><td class="num">${pct(r.contraction, 1)}</td>` +
      `<td class="num">${num(r.max_diff, 3)}</td></tr>`).join('');
}
$('btn-query').addEventListener('click', queryLibrary);
$('btn-reset').addEventListener('click', () => {
  ['q-species', 'q-model', 'q-knots', 'q-min', 'q-max']
    .forEach((id) => { $(id).value = ''; });
  queryLibrary();
});

/* ------------------------------------------------------------ theorems */
async function loadChecks() {
  state.checksLoaded = true;
  const d = await api('/api/check');
  $('check-table').innerHTML =
    '<tr><th>claim</th><th class="num">measured</th><th class="num">expected</th>' +
    '<th>result</th><th>how</th></tr>' +
    d.results.map((r) =>
      `<tr><td>${r.name}</td><td class="num">${r.measured.toFixed(6)}</td>` +
      `<td class="num">${r.expected.toFixed(6)}</td>` +
      `<td class="${r.passed ? 'pass' : 'fail'}">${r.passed ? 'PASS' : 'FAIL'}</td>` +
      `<td class="fine">${r.detail || ''}</td></tr>`).join('');
}

/* ---------------------------------------------------------------- boot */
(async function boot() {
  try {
    $('version').textContent = 'Smoothed SI model';
    loadCurves();
    loadChecks();
    // deep link: #library / #theorems / #studio
    const initial = (location.hash || '').replace('#', '');
    if (['studio', 'library', 'theorems'].includes(initial)) activateTab(initial);
  } catch (err) {
    document.body.insertAdjacentHTML('afterbegin',
      `<p style="padding:12px;background:#fdecea;color:#c0392b">` +
      `Failed to start: ${err.message}</p>`);
  }
})();
