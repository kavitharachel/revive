/* REVIVE replay page. Every value is read from window.REVIVE_DATA (recorded evidence).
   No execution is simulated. All text from evidence is inserted with textContent. */
(function () {
  'use strict';
  const D = window.REVIVE_DATA;
  if (!D) { document.getElementById('main').textContent = 'Evidence data failed to load.'; return; }

  // ---------- helpers ----------
  function el(tag, attrs, ...kids) {
    const n = document.createElement(tag);
    if (attrs) for (const [k, v] of Object.entries(attrs)) {
      if (v === null || v === undefined || v === false) continue;
      if (k === 'class') n.className = v;
      else if (k === 'text') n.textContent = v;
      else if (k.startsWith('on')) n.addEventListener(k.slice(2), v);
      else n.setAttribute(k, v === true ? '' : v);
    }
    for (const k of kids.flat()) if (k !== null && k !== undefined && k !== false) n.append(k.nodeType ? k : document.createTextNode(String(k)));
    return n;
  }
  const $ = (s) => document.querySelector(s);
  const PAIR_NAME = { 'cobol-python': 'COBOL → Python', 'js-python': 'JavaScript → Python' };
  const LEGACY_NAME = { 'cobol-python': 'COBOL', 'js-python': 'JavaScript' };
  const VERDICT = {
    PORT_DEFECT: ['✕', 'Regression — release blocked'],
    APPROVED_DIVERGENCE: ['◆', 'Approved correction — release approved'],
    UNRESOLVED: ['?', 'Held for human review'],
    FAITHFUL: ['✓', 'No difference found'],
  };
  function fnv(s) { let h = 2166136261; for (const c of s) { h ^= c.charCodeAt(0); h = Math.imul(h, 16777619) >>> 0; } return h; }
  function num(s) { const x = parseFloat(String(s).replace(/[,\s]/g, '')); return isFinite(x) ? x : NaN; }
  function cls(card) {
    const v = card.verdict;
    if (card.kind === 'regression' && !card.equivalent) {
      if (v === 'PORT_DEFECT') return 'caught';
      if (v === 'UNRESOLVED') return 'held';
      return 'missed';
    }
    if (v === 'PORT_DEFECT') return 'false_alarm';
    if (v === 'UNRESOLVED') return 'held';
    return 'correct';
  }
  function tally(pid) {
    const cards = D.pairs[pid].cards;
    const t = { regressions: 0, caught: 0, missed: 0, held: 0, approved: 0, approvedOk: 0, equivalent: 0, falseAlarms: 0, cards: cards.length };
    for (const c of cards) {
      const k = cls(c);
      if (c.kind === 'regression' && !c.equivalent) { t.regressions++; if (k === 'caught') t.caught++; if (k === 'missed') t.missed++; }
      if (c.kind === 'approved') { t.approved++; if (k === 'correct') t.approvedOk++; }
      if (c.equivalent) t.equivalent++;
      if (k === 'held') t.held++;
      if (k === 'false_alarm') t.falseAlarms++;
    }
    return t;
  }

  // ---------- hero tiles ----------
  (function tiles() {
    const c = tally('cobol-python'), j = tally('js-python');
    const box = $('#tiles');
    const T = (n, l) => el('div', { class: 'tile' }, el('div', { class: 'num', text: n }), el('div', { class: 'lab', text: l }));
    box.append(
      T(`${c.caught}/${c.regressions}`, 'COBOL regressions caught'),
      T(`${j.caught}/${j.regressions}`, 'JavaScript regressions caught'),
      T(`${c.approvedOk + j.approvedOk}/${c.approved + j.approved}`, 'approved releases recognised'),
      T(String(c.falseAlarms + j.falseAlarms), 'false alarms'),
      T(String(c.held + j.held), 'held for human review'),
      T(String(c.missed + j.missed), 'missed (published)'),
    );
    $('#tiles-source').textContent = `Computed in your browser from ${D.source_paths.results['cobol-python']} and ${D.source_paths.results['js-python']} (seed ${D.pairs['cobol-python'].seed}).`;
  })();

  // ---------- blind challenge ----------
  let pair = 'cobol-python';
  const revealed = new Set();
  function sealedOrder(pid) {
    return D.pairs[pid].cards.map((c) => c).sort((a, b) => fnv(pid + a.port) - fnv(pid + b.port));
  }
  function renderCards() {
    const R = D.pairs[pair];
    $('#run-meta').textContent = `${PAIR_NAME[pair]} · legacy runtime ${R.environment.legacy_runtime} · seed ${R.seed} · ${R.cards.length} cards · recorded ${R.utc} · ${D.source_paths.results[pair]}`;
    const box = $('#cards'); box.replaceChildren();
    sealedOrder(pair).forEach((c, i) => {
      const id = `${pair}:${c.port}`;
      const [icon, label] = VERDICT[c.verdict] || ['', c.verdict];
      const k = cls(c);
      const isRev = revealed.has(id);
      const outcome = !isRev ? 'sealed' : (k === 'missed' ? 'MISSED' : k === 'false_alarm' ? 'FALSE ALARM' : k === 'held' ? 'held' : 'correct');
      box.append(el('button', {
        class: `card b-${c.verdict}`, 'aria-pressed': 'false', 'data-id': id,
        'aria-label': `Card ${String(i + 1).padStart(2, '0')}: ${label}`,
        onclick: (e) => { box.querySelectorAll('.card').forEach((b) => b.setAttribute('aria-pressed', 'false')); e.currentTarget.setAttribute('aria-pressed', 'true'); showCard(c, i); },
      },
        el('div', { class: 'cno', text: `CARD ${String(i + 1).padStart(2, '0')}` }),
        el('div', { class: `cv v v-${c.verdict}`, text: `${icon} ${label.split(' — ')[0]}` }),
        el('div', { class: `co ${outcome === 'MISSED' || outcome === 'FALSE ALARM' ? 'bad' : ''}`, text: isRev ? `${c.port} · ${outcome}` : 'contents sealed' }),
      ));
    });
  }
  function recordsBlock(lines) { return el('pre', { class: 'records', text: (lines || []).join('\n') || '(none recorded)' }); }
  function moneyTable(rows) {
    if (!rows || !rows.length) return el('p', { class: 'section-lede', text: 'No money field differs on this case.' });
    const L = LEGACY_NAME[pair];
    return el('div', { class: 'table-wrap' }, el('table', null,
      el('thead', null, el('tr', null, el('th', { scope: 'col', text: 'Field' }), el('th', { scope: 'col', class: 'num', text: L }), el('th', { scope: 'col', class: 'num', text: 'Python port' }), el('th', { scope: 'col', class: 'num', text: 'Δ port − legacy' }))),
      el('tbody', null, rows.map((m) => el('tr', null,
        el('td', { text: m.field }), el('td', { class: 'num', text: String(m.legacy ?? m.cobol).trim() }),
        el('td', { class: 'num', text: String(m.port).trim() }), el('td', { class: 'num', text: m.delta_port_minus_cobol })))),
    ));
  }
  function showCard(c, i) {
    const box = $('#card-detail'); box.replaceChildren();
    const id = `${pair}:${c.port}`;
    const [icon, label] = VERDICT[c.verdict] || ['', c.verdict];
    const cs = (c.cases || [])[0];
    const g = c.golden || {};
    box.append(
      el('h3', null, `Card ${String(i + 1).padStart(2, '0')} — `, el('span', { class: `v v-${c.verdict}`, text: `${icon} ${label}` })),
      el('dl', { class: 'kv' },
        el('dt', { text: 'Golden tests' }), el('dd', { text: Object.entries(g).map(([k, v]) => `${k} ${v ? 'pass' : 'FAIL'}`).join(' · ') + (c.golden_all_pass ? ' — all pass, so golden tests alone would ship this build' : '') }),
        el('dt', { text: 'Discovery' }), el('dd', { text: `${c.cases_run} cases (${Object.entries(c.by_strategy || {}).map(([k, v]) => `${k} ${v}`).join(', ')}); ${c.cobol_runs} real ${LEGACY_NAME[pair]} runs; ${c.seconds}s` }),
        el('dt', { text: 'Stop reason' }), el('dd', { text: c.stop_reason || '—' }),
        cs ? [el('dt', { text: 'First found' }), el('dd', { text: `by ${cs.strategy} at case ${cs.found_at_case}` }),
          el('dt', { text: 'Minimised' }), el('dd', { text: cs.shrink ? `${cs.shrink.from_records} → ${cs.shrink.to_records} records (${cs.shrink.oracle_runs} legacy runs)` : '—' }),
          el('dt', { text: 'Declared rules in input' }), el('dd', { text: (cs.ledger_rules_input || []).join(', ') || 'none' }),
          el('dt', { text: 'Why' }), el('dd', { text: cs.verdict_reason })] : [],
      ),
      ...(cs ? [el('h3', { text: 'Minimal counterexample (input records)', style: 'margin-top:14px' }), recordsBlock(cs.minimal_records), el('h3', { text: 'Money differences on that input', style: 'margin-top:14px' }), moneyTable(cs.money)] : [el('p', { text: 'No difference was found on this card.' })]),
    );
    const rv = el('div', { class: 'reveal' });
    const doReveal = () => {
      revealed.add(id);
      const k = cls(c);
      const okc = k === 'missed' || k === 'false_alarm' ? 'outcome-bad' : k === 'held' ? 'outcome-held' : 'outcome-ok';
      rv.replaceChildren(el('div', { class: 'revealed' },
        el('div', null, el('strong', { text: 'Inside this build: ' }), c.title, c.equivalent ? ' (equivalent change — behaves like the release)' : ''),
        el('div', null, el('strong', { text: 'Expected: ' }), c.expected, ' · ', el('strong', { text: 'Engine: ' }), c.verdict),
        el('div', { class: okc, text: c.outcome }),
      ));
      renderCards();
    };
    if (revealed.has(id)) doReveal(); else rv.append(el('button', { class: 'btn', onclick: doReveal, text: 'Reveal what was inside' }));
    box.append(rv);
    box.focus({ preventScroll: true });
  }
  document.querySelectorAll('[data-pair]').forEach((b) => b.addEventListener('click', () => {
    pair = b.dataset.pair;
    document.querySelectorAll('[data-pair]').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    $('#card-detail').replaceChildren(); renderCards();
  }));
  renderCards();

  // ---------- correction vs regression ----------
  function variantsTable(cf) {
    return el('div', { class: 'table-wrap' }, el('table', null,
      el('thead', null, el('tr', null, el('th', { scope: 'col', text: 'Replay attempt (legacy behaviour re-created)' }), el('th', { scope: 'col', text: 'Byte-exact match with COBOL' }), el('th', { scope: 'col', text: 'Shadow port SHA-256' }))),
      el('tbody', null, (cf.variants || []).map((v) => el('tr', null,
        el('td', { text: v.key === 'PORT' ? 'none (port as shipped)' : v.switches.join(' + ') }),
        el('td', null, el('span', { class: v.matches_cobol ? 'yes' : 'no', text: v.matches_cobol ? 'yes' : (v.error ? 'error' : 'no') })),
        el('td', { class: 'hash', text: v.shadow_sha256 || '—' })))),
    ));
  }
  (function versus() {
    const names = Object.keys(D.casefiles);
    const ok = names.find((n) => n.startsWith('case-manual-d5-overflow-stale-footer-canonical'));
    const bad = names.find((n) => n.startsWith('case-manual-d5-overflow-stale-footer-M2'));
    const body = $('#versus-body');
    if (!ok || !bad) { body.textContent = 'Case files not present in this build.'; return; }
    for (const [name, good] of [[ok, true], [bad, false]]) {
      const c = D.casefiles[name];
      const fi = c.financial_impact || {};
      const gt = fi.grand_total;
      body.append(el('article', { class: `vcol ${good ? 'ok' : 'bad'}` },
        el('h3', { text: good ? 'Release port (canonical)' : 'Build with a planted regression (M2)' }),
        el('div', { class: `ruling v v-${c.verdict}`, text: `${VERDICT[c.verdict][0]} ${c.verdict}` }),
        el('p', { text: c.verdict_reason }),
        el('p', { class: 'run-meta', text: `Declared rule triggered by the input: ${(c.detected_rules || []).map((r) => `${r.rule} (${r.detail})`).join('; ') || 'none'}` }),
        variantsTable(c.counterfactual || {}),
        gt ? el('p', null, el('strong', { text: 'Grand total: ' }), `COBOL ${gt.cobol.trim()} · port ${gt.port.trim()} · Δ ${gt.delta_port_minus_cobol}`) : null,
        (c.approvals || []).length ? el('p', { class: 'run-meta', text: `Approval on record: ${c.approvals.map((a) => `${a.rule} — ${a.decision}`).join('; ')}` }) : null,
        el('p', { class: 'run-meta', text: `evidence/casefiles/${name}` }),
      ));
    }
  })();

  // ---------- case files ----------
  (function casefiles() {
    const sel = $('#case-select');
    const names = Object.keys(D.casefiles).sort();
    names.forEach((n) => { const c = D.casefiles[n]; sel.append(el('option', { value: n, text: `${c.label} · port ${c.port} · ${c.verdict}` })); });
    function render() {
      const c = D.casefiles[sel.value]; const body = $('#case-body'); body.replaceChildren();
      const dC = new Set(), dP = new Set();
      for (const d of (c.comparison && c.comparison.diffs) || []) { if (d.cobol_line_no) dC.add(d.cobol_line_no); if (d.python_line_no) dP.add(d.python_line_no); }
      const lines = (arr, marks) => el('div', { class: 'outlines' }, (arr || []).map((t, i) => el('div', { class: marks.has(i + 1) ? 'diff' : '', text: t || ' ' })));
      const cob = c.cobol || {}, py = c.python || {};
      body.append(
        el('p', null, el('span', { class: `v v-${c.verdict}`, text: `${(VERDICT[c.verdict] || [''])[0]} ${c.verdict}` }), ' — ', c.verdict_reason),
        el('h3', { text: 'Input records' }), recordsBlock(c.input && c.input.records),
        el('div', { class: 'twocol' },
          el('div', { style: 'min-width:0' }, el('p', { class: 'out-title', text: `COBOL binary (rc ${cob.rc ?? '—'}) · sha256 ${String(cob.sha256 || '').slice(0, 16)}…` }), cob.lines ? lines(cob.lines, dC) : el('p', { class: 'out-title', text: cob.error || 'no output' })),
          el('div', { style: 'min-width:0' }, el('p', { class: 'out-title', text: `Python port · sha256 ${String(py.sha256 || '').slice(0, 16)}…` }), py.lines ? lines(py.lines, dP) : el('p', { class: 'out-title', text: py.error || 'no output' })),
        ),
        el('h3', { text: 'Counterfactual replay', style: 'margin-top:14px' }),
        el('p', { class: 'run-meta', text: `proof: ${(c.counterfactual || {}).proof || '—'} · causal rules: ${((c.counterfactual || {}).causal_rules || []).join(', ') || 'none'}` }),
        variantsTable(c.counterfactual || {}),
        el('h3', { text: 'Money differences', style: 'margin-top:14px' }), moneyTable((c.financial_impact || {}).fields),
        el('p', { class: 'run-meta', text: `${c.schema} · ${c.mode} run ${c.generated_utc} · evidence/casefiles/${sel.value}` }),
      );
    }
    sel.addEventListener('change', render);
    const pref = names.find((n) => n.startsWith('case-mut-M8')) || names[0];
    sel.value = pref; render();
  })();

  // ---------- tooltip ----------
  const tip = el('div', { class: 'tip', role: 'tooltip' }); document.body.append(tip);
  function hover(node, text) {
    node.addEventListener('mousemove', (e) => { tip.textContent = text; tip.style.display = 'block'; tip.style.left = Math.min(e.clientX + 12, innerWidth - 290) + 'px'; tip.style.top = (e.clientY + 12) + 'px'; });
    node.addEventListener('mouseleave', () => { tip.style.display = 'none'; });
  }

  // ---------- business impact ----------
  (function impact() {
    const rows = [];
    for (const pid of ['cobol-python', 'js-python']) {
      for (const c of D.pairs[pid].cards) {
        if (cls(c) !== 'caught') continue;
        const cs = (c.cases || [])[0]; if (!cs || !cs.money || !cs.money.length) { rows.push({ pid, c, m: null }); continue; }
        let best = null;
        for (const m of cs.money) { if (/count/i.test(m.field)) continue; const d = Math.abs(num(m.delta_port_minus_cobol)); if (isFinite(d) && (!best || d > best.d)) best = { d, m }; }
        rows.push({ pid, c, m: best && best.m, d: best ? best.d : 0 });
      }
    }
    const withMoney = rows.filter((r) => r.m && r.d > 0).sort((a, b) => b.d - a.d);
    const noMoney = rows.filter((r) => !r.m || !(r.d > 0));
    const body = $('#impact-body');
    function chart() {
      const max = Math.max(...withMoney.map((r) => r.d));
      const lo = 0.01, hiExp = Math.ceil(Math.log10(max)), hi = Math.pow(10, hiExp);
      const pos = (v) => (Math.log10(Math.max(v, lo)) - Math.log10(lo)) / (Math.log10(hi) - Math.log10(lo)) * 100;
      const wrap = el('div', null, el('p', { class: 'run-meta', text: 'Bar length on a logarithmic scale (each tick = ×100). Exact values are printed.' }));
      const bars = el('div', { class: 'bars', role: 'list' });
      for (const r of withMoney) {
        const L = LEGACY_NAME[r.pid];
        const txt = `${r.c.port} (${PAIR_NAME[r.pid]}): ${r.m.field} — ${L} ${String(r.m.legacy ?? r.m.cobol).trim()}, port ${String(r.m.port).trim()}, Δ ${r.m.delta_port_minus_cobol}`;
        const bar = el('div', { class: 'bar', style: `width:${pos(r.d).toFixed(2)}%` });
        const row = el('div', { class: 'bar-row', role: 'listitem', 'aria-label': txt },
          el('div', { class: 'bar-label', text: r.c.port }),
          el('div', { class: 'bar-track' }, bar), el('span', { class: 'bar-val', text: `${r.m.field} Δ ${r.m.delta_port_minus_cobol}` }));
        hover(row, txt); bars.append(row);
      }
      const ticks = el('div', { class: 'ticks', 'aria-hidden': 'true' });
      for (let e = -2; e <= hiExp; e += 2) { const v = Math.pow(10, e); ticks.append(el('span', { style: `left:${pos(v).toFixed(2)}%`, text: v < 1 ? v.toFixed(2) : v.toLocaleString('en-US') })); }
      wrap.append(bars, el('div', { class: 'axis' }, el('span'), ticks, el('span')));
      return wrap;
    }
    function table() {
      return el('div', { class: 'table-wrap' }, el('table', null,
        el('thead', null, el('tr', null, ['Card', 'Pair', 'What was planted', 'Field', 'Legacy', 'Port', 'Δ port − legacy'].map((h) => el('th', { scope: 'col', text: h })))),
        el('tbody', null, withMoney.concat(noMoney).map((r) => el('tr', null,
          el('td', { text: r.c.port }), el('td', { text: PAIR_NAME[r.pid] }), el('td', { text: r.c.title.replace(/^[A-Z0-9]+: /, '') }),
          el('td', { text: r.m ? r.m.field : 'no money field differs (output structure / refusal)' }),
          el('td', { class: 'num', text: r.m ? String(r.m.legacy ?? r.m.cobol).trim() : '—' }),
          el('td', { class: 'num', text: r.m ? String(r.m.port).trim() : '—' }),
          el('td', { class: 'num', text: r.m ? r.m.delta_port_minus_cobol : '—' })))),
      ));
    }
    function draw(view) { body.replaceChildren(view === 'table' ? table() : chart(), el('p', { class: 'run-meta', text: `${withMoney.length} caught regressions with a money difference; ${noMoney.length} caught on structure or refusal only. Source: recorded challenge results.` })); }
    document.querySelectorAll('[data-impact]').forEach((b) => b.addEventListener('click', () => {
      document.querySelectorAll('[data-impact]').forEach((x) => x.setAttribute('aria-pressed', String(x === b))); draw(b.dataset.impact);
    }));
    draw('chart');
  })();

  // ---------- benchmark ----------
  (function bench() {
    const box = el('div', { class: 'bench-grid' });
    for (const pid of ['js-python', 'cobol-python']) {
      const b = D.benchmarks[pid];
      const runs = b.targeted.runs;
      const bar = (label, s, klass) => {
        const t = `${label}: ${s.detected} of ${s.runs} detected; median ${s.median_cases_when_detected} cases when detected`;
        const row = el('div', { class: 'bar-row', role: 'listitem', 'aria-label': t },
          el('div', { class: 'bar-label', text: label }),
          el('div', { class: 'bar-track' }, el('div', { class: `bar ${klass}`, style: `width:${(s.detected / runs * 100).toFixed(1)}%` })), el('span', { class: 'bar-val', text: `${s.detected} / ${s.runs}` }));
        hover(row, t); return row;
      };
      box.append(el('div', { class: 'bench-card' },
        el('h3', { text: PAIR_NAME[pid] }),
        el('div', { class: 'bars', role: 'list' }, bar('targeted', b.targeted, 'teal'), bar('random', b.random, 'base')),
        el('div', { class: 'chart-legend' }, el('span', null, el('span', { class: 'sw', style: 'background:var(--accent-mark)' }), 'REVIVE targeted'), el('span', null, el('span', { class: 'sw', style: 'background:var(--baseline)' }), 'random baseline')),
        el('p', { class: 'run-meta', text: `seeds ${b.seeds.join(', ')} · ${b.budget_cases_each} cases each · median cases when detected: targeted ${b.targeted.median_cases_when_detected}, random ${b.random.median_cases_when_detected} · ${D.source_paths.benchmarks[pid]}` }),
      ));
    }
    $('#bench-body').append(box, el('p', { class: 'section-lede', text: 'Where both find a defect, random testing is as fast or faster; the advantage is in defects random testing does not reach at this budget.' }));
  })();

  // ---------- manifest ----------
  (function manifest() {
    const tb = $('#manifest tbody');
    for (const f of D.manifest) tb.append(el('tr', null,
      el('td', null, el('a', { href: `evidence/${f.path}`, text: f.path })), el('td', { class: 'num', text: f.bytes.toLocaleString('en-US') }), el('td', { class: 'hash', text: f.sha256 })));
    $('#foot').textContent = `REVIVE · ${D.schema} · ${D.mode} MODE · e2e on the real local server: ${D.e2e.all_passed ? 'all checks passed' : 'FAILED'} (${D.source_paths.e2e}). MIT licence.`;
  })();
})();
