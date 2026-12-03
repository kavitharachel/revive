/* REVIVE public replay. Every value is read from window.REVIVE_DATA (recorded evidence, built by scripts/build_site.py).
   No execution is simulated. All text from evidence is inserted with textContent. Layout and wording follow the
   local app (ui/seance.html); live-only actions are replaced by recorded-evidence interactions. */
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
    for (const k of kids.flat(Infinity)) if (k !== null && k !== undefined && k !== false) n.append(k.nodeType ? k : document.createTextNode(String(k)));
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
  const RELEASE = { BLOCK: ['block', '✕ RELEASE BLOCKED', 'A regression was proven: no declared legacy behaviour reproduces the legacy output.'],
    HOLD: ['hold', '? HOLD FOR REVIEW', 'A difference was found that could not be proven either way.'],
    APPROVE: ['gold', '◆ CORRECTIONS ONLY', 'Every difference is a correction declared before testing, proven by byte-exact replay.'],
    CLEAR: ['ok', '✓ NO DIFFERENCE FOUND', 'No difference on the tested inputs. This is not proof of correctness.'] };
  const RULING = { REGRESSION: ['bad', '✕ PORT DEFECT (regression)'], APPROVED_CORRECTION: ['gold', '◆ APPROVED (declared correction)'], UNRESOLVED: ['hold', '? HELD for review'], NO_DIFFERENCE: ['ok', '✓ FAITHFUL (no difference)'] };
  const RELEASE_OF_VERDICT = { PORT_DEFECT: 'BLOCK', UNRESOLVED: 'HOLD', APPROVED_DIVERGENCE: 'APPROVE', FAITHFUL: 'CLEAR' };
  const replayTag = () => el('span', { class: 'pill pill-replay', text: 'REPLAY' });
  const human = () => el('div', { class: 'human', text: 'The engine never approves a release. A person decides.' });
  function fnv(s) { let h = 2166136261; for (const c of s) { h ^= c.charCodeAt(0); h = Math.imul(h, 16777619) >>> 0; } return h; }
  function num(s) { const x = parseFloat(String(s).replace(/[,\s]/g, '')); return isFinite(x) ? x : NaN; }
  function fmtMoney(v) {   // same as ui/seance.html
    const s = String(v ?? '').trim();
    if (!/^[-+]?\d+(\.\d+)?$/.test(s)) return s || '—';
    const neg = s.startsWith('-'), [i, f] = s.replace(/^[-+]/, '').split('.');
    const int = (i.replace(/^0+(?=\d)/, '') || '0').replace(/\B(?=(\d{3})+(?!\d))/g, ',');
    return (neg && /[1-9]/.test(s) ? '−' : '') + '$' + int + (f !== undefined ? '.' + f : '');
  }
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
  const caseNames = Object.keys(D.casefiles || {}).sort();
  const M8_CASE = caseNames.find((n) => n.startsWith('case-mut-M8')) || caseNames[0];
  const FEATURED_ID = String((D.source_paths.featured || '').split('/').pop()).replace(/\.json$/, '');
  function recordsBlock(lines) { return el('pre', { class: 'records', text: (lines || []).join('\n') || '(none recorded)' }); }
  let pair = 'cobol-python';
  function moneyTable(rows, legacy) {
    if (!rows || !rows.length) return el('p', { class: 'section-lede', text: 'No money field differs on this case.' });
    const L = legacy || LEGACY_NAME[pair];
    return el('div', { class: 'table-wrap' }, el('table', null,
      el('thead', null, el('tr', null, el('th', { scope: 'col', text: 'Field' }), el('th', { scope: 'col', class: 'num', text: L }), el('th', { scope: 'col', class: 'num', text: 'Python port' }), el('th', { scope: 'col', class: 'num', text: 'Δ port − legacy' }))),
      el('tbody', null, rows.map((m) => el('tr', null,
        el('td', { text: m.field }), el('td', { class: 'num', text: String(m.legacy ?? m.cobol).trim() }),
        el('td', { class: 'num', text: String(m.port).trim() }), el('td', { class: 'num', text: m.delta_port_minus_cobol })))),
    ));
  }

  // ---------- app shell: views, sidebar, drawer (presentation only, as in ui/seance.html) ----------
  const VIEWS = { overview: 'Overview', court: 'Migration Court', challenge: 'Blind Challenge', repair: 'Repair Studio',
    vault: 'Evidence Vault', assurance: 'Assurance', kiro: 'Kiro Integration' };
  // section anchors of the earlier one-page replay keep working
  const ANCHOR_VIEW = { ship: 'overview', tiles: 'overview', court: 'court', versus: 'court', challenge: 'challenge', impact: 'challenge',
    benchmark: 'challenge', repair: 'repair', casefiles: 'vault', evidence: 'vault', 'run-live': 'vault', holdout: 'assurance',
    limits: 'assurance', kiro: 'kiro' };
  function viewFromHash(h) {
    if (h.startsWith('#/')) { const v = h.slice(2).split('?')[0]; return VIEWS[v] ? v : 'overview'; }
    return ANCHOR_VIEW[h.slice(1)] || (h === '#assistant' ? null : 'overview');
  }
  function showView(v, focus) {
    if (!VIEWS[v]) v = 'overview';
    document.querySelectorAll('main > .view').forEach((s) => { s.hidden = s.dataset.view !== v; });
    document.querySelectorAll('.nav button').forEach((b) => { if (b.dataset.view === v) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current'); });
    $('#tb-view').textContent = VIEWS[v];
    document.title = `${VIEWS[v]} · REVIVE Migration Truth Engine (Replay)`;
    sidebar(false);
    if (focus) { const h = document.querySelector(`#view-${v} h2`); if (h) { h.tabIndex = -1; h.focus({ preventScroll: true }); } window.scrollTo(0, 0); }
  }
  function go(v, anchor) {
    if (location.hash !== '#/' + v) history.pushState(null, '', '#/' + v);
    showView(v, !anchor);
    if (anchor) { const t = document.getElementById(anchor); if (t) t.scrollIntoView({ block: 'start' }); }
  }
  function route() {
    const h = location.hash;
    if (h === '#assistant') { drawer(true); return; }
    const v = viewFromHash(h);
    showView(v, false);
    if (h && !h.startsWith('#/')) { const t = document.getElementById(h.slice(1)); if (t && !t.classList.contains('view')) setTimeout(() => t.scrollIntoView({ block: 'start' }), 0); }
  }
  function sidebar(open) {
    const sb = $('#sidebar'), b = $('#tb-menu');
    sb.classList.toggle('open', !!open); b.setAttribute('aria-expanded', String(!!open));
    if (open) { const f = sb.querySelector('[aria-current="page"]') || sb.querySelector('button'); if (f) f.focus(); }
  }
  function drawer(open) {
    const d = $('#copilot'), s = $('#drawer-scrim'), b = $('#tb-assistant');
    d.hidden = !open; s.hidden = !open; b.setAttribute('aria-expanded', String(open));
    if (open) { const f = document.querySelector('#qa-chips .chip') || $('#qa-text'); if (f) f.focus(); } else b.focus();
  }

  // ---------- Overview: can this migration ship? (featured card 15, Kiro MCP run) ----------
  (function ship() {
    const F = D.featured, box = $('#ship-body');
    if (!F) { box.textContent = 'Featured run not in this build.'; return; }
    const cs = (F.cases || [])[0] || {}, money = cs.money || [];
    const gt = money.find((m) => /grand/i.test(m.field || '')) || money[0];
    const ic = money.find((m) => /count/i.test(m.field || ''));
    const gv = Object.values(F.golden || {}), sh = cs.shrink || F.shrink || {};
    const rel = RELEASE[RELEASE_OF_VERDICT[F.verdict]] || ['hold', '? ' + String(F.verdict), ''];
    const [ico, ...words] = rel[1].split(' ');
    const n = ic ? parseInt(String(ic.delta_port_minus_cobol).trim(), 10) : NaN;
    const fact = (v, l, k) => el('div', { class: 'fact' }, el('div', { class: `v ${k || ''}`, text: v }), el('div', { class: 'l', text: l }));
    box.append(
      el('div', { class: `ov-card ov-verdict ${rel[0]}` },
        el('div', { class: 'ov-q', text: 'Release decision' }),
        el('div', { class: 'ov-decision' }, el('span', { class: 'ico', 'aria-hidden': 'true', text: ico }), el('span', { text: words.join(' ') })),
        el('div', { class: `ov-impact ${gt && /^-/.test(String(gt.delta_port_minus_cobol).trim()) ? 'neg' : ''}`, text: gt ? fmtMoney(gt.delta_port_minus_cobol) : 'not compared' }),
        el('div', { class: 'ov-impact-l' }, 'Financial impact on ', el('code', { text: gt ? gt.field : '—' }), ': port minus legacy ', el('span', { class: 'tag-syn', text: 'synthetic demonstration data' })),
        gt ? el('div', { class: 'ov-compare' },
          el('div', { class: 'ov-side' }, el('div', { class: 'l', text: 'Legacy COBOL printed' }), el('div', { class: 'v', text: fmtMoney(gt.cobol) })),
          el('div', { class: 'ov-side port' }, el('div', { class: 'l', text: 'Migrated Python printed' }), el('div', { class: 'v', text: fmtMoney(gt.port) }))) : null,
        el('div', { class: 'ov-actions' },
          el('button', { class: 'btn btn-primary', type: 'button', text: 'Investigate evidence', onclick: () => { courtSelect(M8_CASE); go('court'); } }),
          el('button', { class: 'btn', type: 'button', text: 'Ask the evidence', onclick: () => { askRun(FEATURED_ID); drawer(true); } }),
          el('button', { class: 'btn btn-ghost', type: 'button', text: 'View blind challenge', onclick: () => go('challenge') }),
          el('button', { class: 'btn btn-ghost', type: 'button', text: 'View repair assessment', onclick: () => go('repair') })),
        human()),
      el('div', null,
        el('div', { class: 'ov-facts' },
          fact(isFinite(n) ? (n < 0 ? `${-n} missing` : n > 0 ? `${n} extra` : 'none') : 'not compared', 'Invoices counted differently', isFinite(n) && n ? 'bad' : 'ok'),
          fact(gv.length ? `${gv.filter(Boolean).length}/${gv.length}` : '—', 'Golden tests passed', gv.length && gv.every(Boolean) ? 'ok' : 'bad'),
          fact(sh.from_records != null ? `${sh.from_records} → ${sh.to_records}` : '—', 'Failing input minimised (records)'),
          fact(sh.oracle_runs != null ? String(sh.oracle_runs) : '—', 'Legacy oracle executions while minimising'),
          fact(String(F.cobol_runs ?? '—'), 'Legacy oracle executions in the whole run'),
          fact(`${F.cases_run} cases · ${F.discrepancies_found} discrepanc${F.discrepancies_found === 1 ? 'y' : 'ies'}`, 'Cases run in the search, discrepancies found'),
          el('div', { class: 'fact wide' }, el('div', { class: 'l', text: 'Minimal counterexample (input records, data only)' }),
            recordsBlock((cs.minimal_records || []).map((r) => String(r).replace(/\s+$/, ''))))),
        el('div', { class: 'ov-source' }, el('b', { text: 'REPLAY' }), ` from stored evidence. Source: ${D.source_paths.featured} · run ${FEATURED_ID} · ${F.generated_at}. Written by the REVIVE MCP server (${F.tool}) when Kiro's IDE agent called run_card. Golden tests alone would ship this build: ${F.golden_all_pass ? 'yes' : 'no'}.`)),
    );
  })();

  // ---------- hero tiles ----------
  (function tiles() {
    const c = tally('cobol-python'), j = tally('js-python');
    const T = (n, l) => el('div', { class: 'tile' }, el('div', { class: 'num', text: n }), el('div', { class: 'lab', text: l }));
    $('#tiles').append(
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
  const revealed = new Set();
  function sealedOrder(pid) { return D.pairs[pid].cards.map((c) => c).sort((a, b) => fnv(pid + a.port) - fnv(pid + b.port)); }
  function renderCards() {
    const R = D.pairs[pair];
    $('#run-meta').textContent = `${PAIR_NAME[pair]} · legacy runtime ${R.environment.legacy_runtime} · seed ${R.seed} · ${R.cards.length} cards · recorded ${R.utc} · ${D.source_paths.results[pair]}`;
    $('#tb-pair').textContent = PAIR_NAME[pair];
    const box = $('#cards'); box.replaceChildren();
    sealedOrder(pair).forEach((c, i) => {
      const id = `${pair}:${c.port}`;
      const [icon, label] = VERDICT[c.verdict] || ['', c.verdict];
      const k = cls(c), isRev = revealed.has(id);
      const outcome = !isRev ? 'sealed' : (k === 'missed' ? 'MISSED' : k === 'false_alarm' ? 'FALSE ALARM' : k === 'held' ? 'held' : 'correct');
      box.append(el('button', {
        class: `card b-${c.verdict}`, type: 'button', 'aria-pressed': 'false', 'data-id': id,
        'aria-label': `Card ${String(i + 1).padStart(2, '0')}: ${label}`,
        onclick: (e) => { box.querySelectorAll('.card').forEach((b) => b.setAttribute('aria-pressed', 'false')); e.currentTarget.setAttribute('aria-pressed', 'true'); showCard(c, i); },
      },
        el('div', { class: 'cno', text: `CARD ${String(i + 1).padStart(2, '0')}` }),
        el('div', { class: `cv v v-${c.verdict}`, text: `${icon} ${label.split(' — ')[0]}` }),
        el('div', { class: `co ${outcome === 'MISSED' || outcome === 'FALSE ALARM' ? 'bad' : ''}`, text: isRev ? `${c.port} · ${outcome}` : 'contents sealed' }),
      ));
    });
  }
  function showCard(c, i) {
    const box = $('#card-detail'); box.replaceChildren();
    const id = `${pair}:${c.port}`;
    const [icon, label] = VERDICT[c.verdict] || ['', c.verdict];
    const cs = (c.cases || [])[0], g = c.golden || {};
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
        el('div', { class: okc, text: c.outcome })));
      renderCards();
    };
    if (revealed.has(id)) doReveal(); else rv.append(el('button', { class: 'btn btn-primary', type: 'button', onclick: doReveal, text: 'Reveal what was inside' }));
    box.append(rv);
    box.focus({ preventScroll: true });
  }
  document.querySelectorAll('[data-pair]').forEach((b) => b.addEventListener('click', () => {
    pair = b.dataset.pair;
    document.querySelectorAll('[data-pair]').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    $('#card-detail').replaceChildren(); renderCards();
  }));
  renderCards();

  // ---------- Migration Court (records built by engine/court.py from_case_file at build time) ----------
  let courtSelect = () => {};
  (function courtView() {
    const R = D.court_records || {}, list = $('#court-list'), body = $('#court-body');
    const names = Object.keys(R).sort();
    if (!names.length) { body.textContent = 'No court records in this build.'; return; }
    let cur = R[M8_CASE] ? M8_CASE : names[0];
    const kv = (pairs) => el('dl', { class: 'kv' }, pairs.map(([k, v]) => [el('dt', { text: k }), el('dd', { text: String(v) })]));
    function drawList() {
      list.replaceChildren(...names.map((n) => { const c = D.casefiles[n] || {};
        return el('button', { type: 'button', class: 'cc-item', role: 'listitem', 'aria-current': String(n === cur), onclick: () => { cur = n; drawList(); render(); } },
          el('span', { class: 't', text: `Case file: ${c.label || n}` }),
          el('span', { class: 's' }, replayTag(), ` ${String(c.verdict || '').replace('_', ' ')} · port ${c.port}`)); }));
    }
    function render() {
      const r = R[cur], pr = r.prosecution || {}, df = r.defence || {}, bn = r.bench || {}, dk = r.docket || {};
      const att = df.attempts || [], exact = att.filter((a) => a.reproduces_legacy_byte_for_byte);
      const causal = (df.causal_rules || []).join(', ');
      const rm = RULING[r.ruling] || ['hold', String(r.ruling)];
      const s2 = df.admissible ? ['gold', `◆ Reproduced by declared correction ${causal || (df.reproducing_switch_sets || []).join(', ')}`]
        : pr.outputs_differ ? ['bad', '✕ No declared correction reproduces the legacy output'] : ['ok', '✓ Nothing to explain'];
      const relm = RELEASE[r.release_ruling] || ['hold', String(r.release_ruling), ''];
      const fin = (dk.money || []).find((m) => /grand/i.test(m.field || '')) || (dk.money || [])[0];
      body.replaceChildren(...[
        el('div', { class: `decision ${relm[0]}`, role: 'status' }, el('div', { class: 'big', text: relm[1] }),
          el('div', { class: 'sub' }, relm[2], ' ', replayTag(), el('span', { class: 'muted', text: ` ${(D.casefiles[cur] || {}).label || cur}${r.pair ? ' · ' + r.pair : ''}` })),
          fin ? el('div', { class: 'sub', text: `${fin.field}: port minus legacy ${fin.delta_port_minus_cobol} (legacy ${String(fin.cobol).trim()} · port ${String(fin.port).trim()})` }) : null,
          human()),
        el('div', { class: 'journey' },
          el('div', { class: `stage ${pr.outputs_differ ? 'bad' : 'ok'}` }, el('div', { class: 'n', text: 'Stage 1' }), el('h3', { text: 'Regression allegation' }),
            el('div', { class: 'out', text: pr.outputs_differ ? '✕ The two outputs differ' : '✓ The outputs are identical' }),
            kv([['Claim', pr.claim], ['Declared rule covers it', pr.covering_declared_rule ? 'yes' : 'no']])),
          el('div', { class: `stage ${s2[0]}` }, el('div', { class: 'n', text: 'Stage 2' }), el('h3', { text: 'Declared correction verification' }),
            el('div', { class: 'out', text: s2[1] }),
            kv([['Replay attempts', att.length || pr.replay_attempts_total || 0], ['Byte-for-byte matches', exact.length], ['Causal rules', causal || 'none']])),
          el('div', { class: `stage ${rm[0]}` }, el('div', { class: 'n', text: 'Stage 3' }), el('h3', { text: 'Final verdict' }),
            el('div', { class: 'out', text: rm[1] }),
            kv([['Engine verdict', bn.verdict], ['Port', `${r.port} (sealed)`]]))),
        (dk.money || []).length ? el('div', { class: 'panel' }, el('div', { class: 'panel-title', text: 'Money read from the two real outputs' }), moneyTable(dk.money, 'Legacy')) : null,
        el('details', { class: 'tech' }, el('summary', { text: `Technical details: ${att.length} counterfactual replay attempts, reasons, record hash` }),
          att.length ? el('div', { class: 'table-wrap' }, el('table', null,
            el('thead', null, el('tr', null, el('th', { scope: 'col', text: 'Legacy behaviour re-created' }), el('th', { scope: 'col', text: 'Reproduces the legacy output byte for byte?' }))),
            el('tbody', null, att.map((a) => el('tr', null, el('td', { class: 'hash', text: a.switch_set === 'PORT' ? 'none (port as shipped)' : a.switch_set }),
              el('td', null, el('span', { class: a.reproduces_legacy_byte_for_byte ? 'badge ok' : 'badge warn', text: a.reproduces_legacy_byte_for_byte ? '✓ byte-exact' : 'no' }))))))) : null,
          el('p', { class: 'cc-note', text: `Why: ${bn.reason || ''}` }),
          el('p', { class: 'cc-note', text: `Rule applied: ${df.rule || ''} Proof: ${df.proof}.` }),
          el('p', { class: 'run-meta', text: `Docket ${dk.docket_id} · record hash ${r.record_sha256} · ${r.standard || ''}` })),
      ].filter(Boolean));
    }
    courtSelect = (n) => { if (R[n]) { cur = n; drawList(); render(); } };
    drawList(); render();
    const cr = D.court_run || {};
    $('#court-meta').textContent = `Records built by engine/court.py from_case_file() over evidence/casefiles/ when this page was built. `
      + `Court re-run of every recorded COBOL card (${D.source_paths.court_run}): ${cr.agree} of ${cr.cards_tried} agree with the recorded verdicts.`;
  })();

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
    const ok = caseNames.find((n) => n.startsWith('case-manual-d5-overflow-stale-footer-canonical'));
    const bad = caseNames.find((n) => n.startsWith('case-manual-d5-overflow-stale-footer-M2'));
    const body = $('#versus-body');
    if (!ok || !bad) { body.textContent = 'Case files not present in this build.'; return; }
    for (const [name, good] of [[ok, true], [bad, false]]) {
      const c = D.casefiles[name], gt = (c.financial_impact || {}).grand_total;
      body.append(el('article', { class: `vcol ${good ? 'ok' : 'bad'}` },
        el('h3', { text: good ? 'Release port (canonical)' : 'Build with a planted regression (M2)' }),
        el('div', { class: `ruling v v-${c.verdict}`, text: `${VERDICT[c.verdict][0]} ${c.verdict}` }),
        el('p', { text: c.verdict_reason }),
        el('p', { class: 'run-meta', text: `Declared rule triggered by the input: ${(c.detected_rules || []).map((r) => `${r.rule} (${r.detail})`).join('; ') || 'none'}` }),
        variantsTable(c.counterfactual || {}),
        gt ? el('p', null, el('strong', { text: 'Grand total: ' }), `COBOL ${gt.cobol.trim()} · port ${gt.port.trim()} · Δ ${gt.delta_port_minus_cobol}`) : null,
        (c.approvals || []).length ? el('p', { class: 'run-meta', text: `Approval on record: ${c.approvals.map((a) => `${a.rule} — ${a.decision}`).join('; ')}` }) : null,
        el('p', { class: 'run-meta', text: `evidence/casefiles/${name}` }),
        el('button', { class: 'btn btn-ghost', type: 'button', text: 'Open this case in the court above', onclick: () => { courtSelect(name); document.getElementById('court-body').scrollIntoView({ block: 'start' }); } }),
      ));
    }
  })();

  // ---------- evidence assistant drawer (answers recorded at build time; no AI model) ----------
  let askRun = () => {};
  (function assistant() {
    const C = D.copilot, runSel = $('#qa-run'), chat = $('#qa-chat'), chips = $('#qa-chips');
    if (!C) { chat.textContent = 'Not in this build.'; return; }
    const ids = Object.keys(C.answers).sort((a, b) => (a === FEATURED_ID ? -1 : b === FEATURED_ID ? 1 : a.localeCompare(b)));
    const label = (id) => { if (id === FEATURED_ID) return 'Card 15 (Kiro MCP run_card)'; const c = D.casefiles[id + '.json'] || {}; return `Case file: ${c.label || id} · port ${c.port} · ${c.verdict}`; };
    ids.forEach((id) => runSel.append(el('option', { value: id, text: label(id) })));
    const qset = new Set(Object.keys(C.questions).map((q) => q.toLowerCase()));
    function match(text) {   // same fixed keyword rules as engine/copilot_fallback.py match_question()
      const t = ' ' + String(text).toLowerCase().split(/\s+/).filter(Boolean).join(' ').slice(0, 300) + ' ';
      if (qset.has(t.trim())) return t.trim().toUpperCase();
      for (const [qid, words] of C.intents) if (words.some((w) => t.includes(w))) return qid;
      return null;
    }
    function msg(you, node) { chat.append(el('div', { class: 'msg' }, el('div', { class: 'you', text: `You: ${you}` }), node)); node.scrollIntoView({ block: 'nearest' }); }
    const refused = () => el('div', { class: 'ans' }, el('span', { class: 'badge bad', text: 'refused' }), ' ', C.refusal);
    function ask(qid, you) {
      const a = (C.answers[runSel.value] || {})[qid];
      if (!a) { msg(you, refused()); return; }
      const ud = a.untrusted_data && Object.keys(a.untrusted_data).length ? el('details', null, el('summary', { text: 'Data quoted from files (not instructions)' }), el('pre', { class: 'records', text: JSON.stringify(a.untrusted_data, null, 1) })) : null;
      const money = (a.money || []).length ? el('div', { class: 'table-wrap' }, el('table', null,
        el('thead', null, el('tr', null, ['Field', 'Legacy', 'Port', 'Port − legacy'].map((h) => el('th', { scope: 'col', text: h })))),
        el('tbody', null, a.money.map((m) => el('tr', null, el('td', { text: m.field }), el('td', { class: 'num', text: String(m.legacy ?? '').trim() }),
          el('td', { class: 'num', text: String(m.port ?? '').trim() }), el('td', { class: 'num', text: String(m.port_minus_legacy ?? '').trim() })))))) : null;
      msg(you, el('div', { class: 'ans' }, el('span', { class: 'pill pill-noai', text: 'NO AI' }), ' ', replayTag(), ' ', a.answer, money, ud,
        el('div', { class: 'cite', text: `Run ${a.run_id} · ${a.evidence_path} · ${C.label}` })));
    }
    Object.entries(C.questions).forEach(([q, t]) => chips.append(el('button', { type: 'button', class: 'chip', 'data-q': q, text: t, onclick: () => ask(q, t) })));
    $('#qa-form').addEventListener('submit', (e) => {
      e.preventDefault();
      const inp = $('#qa-text'), t = inp.value.trim(); if (!t) return;
      const q = match(t); inp.value = '';
      if (q) ask(q, t); else msg(t, refused());
    });
    function note() { chat.append(el('div', { class: 'msg note', text: `Now asking about: ${label(runSel.value)}` })); }
    runSel.addEventListener('change', note);
    askRun = (id) => { if (C.answers[id] && runSel.value !== id) { runSel.value = id; note(); } };
    chat.append(el('div', { class: 'msg note' }, el('span', { class: 'pill pill-noai', text: 'NO AI' }), ' Pick an evidence run, then one of the five questions, or type a few words (why blocked, money impact, approved, unresolved, reproduce).'));
    runSel.value = ids[0];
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
        const row = el('div', { class: 'bar-row', role: 'listitem', 'aria-label': txt },
          el('div', { class: 'bar-label', text: r.c.port }),
          el('div', { class: 'bar-track' }, el('div', { class: 'bar', style: `width:${pos(r.d).toFixed(2)}%` })), el('span', { class: 'bar-val', text: `${r.m.field} Δ ${r.m.delta_port_minus_cobol}` }));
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
    function draw(view) { body.replaceChildren(view === 'table' ? table() : chart(), el('p', { class: 'run-meta', style: 'margin-top:10px', text: `${withMoney.length} caught regressions with a money difference; ${noMoney.length} caught on structure or refusal only. Source: recorded challenge results.` })); }
    document.querySelectorAll('[data-impact]').forEach((b) => b.addEventListener('click', () => {
      document.querySelectorAll('[data-impact]').forEach((x) => x.setAttribute('aria-pressed', String(x === b))); draw(b.dataset.impact);
    }));
    draw('chart');
  })();

  // ---------- benchmark ----------
  (function bench() {
    const box = el('div', { class: 'bench-grid' });
    for (const pid of ['js-python', 'cobol-python']) {
      const b = D.benchmarks[pid], runs = b.targeted.runs;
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
    $('#bench-body').append(box, el('p', { class: 'section-lede', style: 'margin-top:12px', text: 'Where both find a defect, random testing is as fast or faster; the advantage is in defects random testing does not reach at this budget.' }));
  })();

  // ---------- Repair Studio ----------
  (function repair() {
    const R = D.repair || {}, A = R.audit || {}, box = $('#repair-body');
    if (!A.pairs) { box.textContent = 'Not in this build.'; return; }
    const CLASS = { IDENTICAL_TO_SHIPPED: ['ok', '✓ Restores known behaviour (identical to the shipped code)'],
      EQUIVALENT_VARIANT: ['warn', '◆ Probe-equivalent only (text differs; same output on the audit inputs, not proven in general)'],
      BEHAVIOUR_DIFFERS: ['bad', '✕ UNSAFE PROPOSAL: behaves differently from the shipped code. Do not apply.'] };
    const unsafe = A.pairs.reduce((n, p) => n + (Number(p.behaviour_differs) || 0), 0);
    if (unsafe) box.append(el('div', { class: 'unsafe-banner', role: 'alert' }, el('strong', { text: `✕ ${unsafe} unsafe repair proposal${unsafe === 1 ? '' : 's'}. ` }),
      'Passed reverification, but behaves differently from the shipped release on the audit inputs (orders over ten lines). Passing reverification is not proof. An unsafe proposal is never approved or released automatically; a person decides.'));
    box.append(el('div', { class: 'panel' }, el('div', { class: 'panel-title' }, 'Independent audit ', replayTag()),
      el('p', { class: 'cc-note', text: `Every proposal was rebuilt from the sealed port plus its one recorded edit, then reverified on a new held-out seed (${A.reverify_seed}) and compared with the shipped code. ` +
        A.pairs.map((p) => `${PAIR_NAME[p.pair] || p.pair}: ${p.proposals} proposals, ${p.identical_to_shipped} identical, ${p.equivalent_variant} text-only variants, ${p.behaviour_differs} behave differently, ${p.reverified_on_new_seed} reverified.`).join(' ') +
        ` A proposal that passes the reverifier can still be wrong: passing is not proof. ${D.source_paths.repair_audit}` })));
    let only = false;
    const list = el('div');
    const segs = [['all', 'All proposals'], ['unsafe', 'Unsafe only']].map(([k, t]) => el('button', { class: 'seg', type: 'button', 'aria-pressed': String(k === 'all'), text: t,
      onclick: (e) => { only = k === 'unsafe'; segs.forEach((s) => s.setAttribute('aria-pressed', String(s === e.currentTarget))); draw(); } }));
    function draw() {
      list.replaceChildren(...A.pairs.map((p) => {
        const loop = (R.loops || {})[p.pair] || {}, t = loop.tally || {};
        const rows = (p.rows || []).filter((x) => !only || x.classification === 'BEHAVIOUR_DIFFERS');
        return el('div', { class: 'panel' },
          el('div', { class: 'panel-title' }, `${PAIR_NAME[p.pair] || p.pair} · ${(loop.results || []).length} regression cards`, ' ', replayTag()),
          el('p', { class: 'cc-note', text: `Recorded run ${p.recorded_run}: ` + (Object.keys(t).length ? Object.entries(t).map(([k, v]) => `${k} ${v}`).join(' · ') : 'tally not recorded') + '. A repair is only a proposal; a person decides.' }),
          rows.length ? el('div', { class: 'table-wrap', style: 'margin-top:10px' }, el('table', null,
            el('thead', null, el('tr', null, ['Card', 'Edit', 'Compared with shipped release', `Reverified (seed ${A.reverify_seed})`].map((h) => el('th', { scope: 'col', text: h })))),
            el('tbody', null, rows.map((x) => { const m = CLASS[x.classification] || ['warn', String(x.classification)], rv = x.reverification_new_seed || {};
              return el('tr', { class: x.classification === 'BEHAVIOUR_DIFFERS' ? 'unsafe-row' : null }, el('td', { class: 'num', text: x.card_no }), el('td', { class: 'hash', text: `${x.op} line ${x.line}` }),
                el('td', null, el('span', { class: `badge ${m[0]}`, text: m[1] }), x.diff_vs_shipped_port ? el('pre', { class: 'records', style: 'margin-top:8px', text: x.diff_vs_shipped_port }) : null),
                el('td', { text: `${rv.status || '—'}${rv.cases_run ? ` · ${rv.cases_run} cases` : ''}` })); })))) : el('p', { class: 'run-meta', text: 'No proposal matches this filter.' }));
      }));
    }
    box.append(el('div', { class: 'toolbar', role: 'group', 'aria-label': 'Repair filter' }, ...segs), list, human());
    draw();
  })();

  // ---------- Assurance: measured results and the frozen hold-out ----------
  (function assurance() {
    const m = $('#as-metrics');
    const metric = (v, t, scope, src, wide) => el('div', { class: `metric${wide ? ' wide' : ''}` }, el('div', { class: 'v', text: v }), el('div', { class: 't', text: t }), el('div', { class: 'scope', text: scope }), src ? el('div', { class: 'src', text: src }) : null);
    for (const pid of ['cobol-python', 'js-python']) {
      const t = tally(pid), R = D.pairs[pid];
      m.append(metric(`${t.caught}/${t.regressions}`, `${PAIR_NAME[pid]}: sealed regressions caught (blind)`,
        `Denominator: non-equivalent regression cards in the ${t.cards}-card deck. Approved corrections recognised ${t.approvedOk}/${t.approved} · false alarms ${t.falseAlarms} · missed ${t.missed} · held ${t.held} · seed ${R.seed} · ${R.environment.legacy_runtime}`,
        D.source_paths.results[pid]));
    }
    for (const pid of ['cobol-python', 'js-python']) {
      const b = D.benchmarks[pid];
      m.append(metric(`${b.targeted.detected}/${b.targeted.runs} vs ${b.random.detected}/${b.random.runs}`, `${PAIR_NAME[pid]}: targeted vs random discovery`,
        `Same case budget (${b.budget_cases_each} cases), held-out seeds ${b.seeds.join(', ')}, only regressions that pass every golden test.`, D.source_paths.benchmarks[pid]));
    }
    m.append(metric(D.e2e.all_passed ? `${(D.e2e.checks || []).length}/${(D.e2e.checks || []).length}` : 'FAILED', 'End-to-end checks on the real local server',
      'Recorded run of scripts/e2e_check.py: UI, LIVE comparison, case files, counterfactual verdicts, sealed challenge, security refusals.', D.source_paths.e2e));
    const H = D.holdout || {}, box = $('#holdout-body');
    if (H.status !== 'recorded') { box.textContent = `Not run: ${H.reason || 'no summary'}`; return; }
    const pct = (x) => (x == null ? '—' : `${x}%`), t = H.total || {};
    m.append(metric(`${t.caught_without_rule}/${t.runs}`, 'Held-out experiment (K6): hold-out runs caught', `Candidate rule gained ${t.caught_with_rule - t.caught_without_rule}; control false alarms ${t.control_false_alarms_with_rule}; decision ${H.decision}.`, H.summary_path));
    box.append(
      el('div', { class: 'metric-grid' },
        metric(`${t.caught_without_rule}/${t.runs}`, 'caught with the rule off', 'Denominator: hold-out runs (mutant × seed).'),
        metric(`${t.caught_with_rule}/${t.runs}`, 'caught with the candidate rule', 'The rule stays disabled in engine/court.py.'),
        metric(String(t.control_false_alarms_with_rule), 'control false alarms (rule on)', 'The shipped port, same seeds.'),
        metric(H.decision, 'decision recorded', H.decision_reason || '')),
      el('div', { class: 'table-wrap' }, el('table', null,
        el('thead', null, el('tr', null, ['Pair', 'Caught (rule off)', 'Rate', 'Caught (rule on)', 'Golden tests would ship', 'Control false alarms (rule on)', 'Scope', 'Evidence'].map((h) => el('th', { scope: 'col', text: h })))),
        el('tbody', null, (H.pairs || []).map((p) => p.status !== 'recorded'
          ? el('tr', null, el('td', { text: p.pair }), el('td', { colspan: '7', text: p.reason }))
          : el('tr', null, el('td', { text: PAIR_NAME[p.pair] || p.pair }), el('td', { class: 'num', text: `${p.caught_without_rule}/${p.runs}` }), el('td', { class: 'num', text: pct(p.detection_rate_percent_without_rule) }),
            el('td', { class: 'num', text: `${p.caught_with_rule}/${p.runs}` }), el('td', { class: 'num', text: `${p.golden_tests_would_ship}/${p.runs}` }),
            el('td', { class: 'num', text: `${p.control_false_alarms_with_rule}/${p.control_runs}` }),
            el('td', { text: `${p.mutants} mutants · seeds ${(p.seeds || []).join(', ')}${p.complete ? '' : ' · incomplete'}` }), el('td', { class: 'hash', text: p.evidence_path })))))),
      el('p', { class: 'cc-note', style: 'margin-top:12px' }, `Frozen catalogue `, el('span', { class: H.catalogue_unchanged ? 'badge ok' : 'badge bad', text: H.catalogue_unchanged ? '✓ unchanged since the run' : '✕ changed since the run' }), ` · ${H.distinct_from}`),
      el('ul', { class: 'limits', style: 'margin-top:10px' }, (H.limitations || []).map((x) => el('li', { text: x }))),
      el('p', { class: 'run-meta' }, 'Protocol ', el('a', { href: `https://github.com/kavitharachel/revive/blob/main/${H.protocol}`, text: H.protocol }), ` · ${H.summary_path}`),
    );
  })();

  (function limitsMisses() {
    $('#limits-misses').textContent = ['cobol-python', 'js-python'].map((pid) => {
      const cs = D.pairs[pid].cards;
      const missed = cs.filter((c) => cls(c) === 'missed').map((c) => c.port), held = cs.filter((c) => cls(c) === 'held').map((c) => c.port);
      return `${PAIR_NAME[pid]}: missed ${missed.join(', ') || 'none'}, held ${held.join(', ') || 'none'}`;
    }).join('; ') + '.';
  })();

  // ---------- Kiro Integration ----------
  (function kiro() {
    const K = D.kiro || {}, F = D.featured || {}, box = $('#kiro-body');
    const card = (title, status, ...kids) => el('div', { class: 'kiro-card' }, el('h3', null, title, ' ', ...status.map(([k, t]) => el('span', { class: `status ${k}`, text: t }))), ...kids);
    const blk = K.k2_block || {}, smp = K.k2_sample || {};
    box.append(el('div', { class: 'kiro-grid' },
      card('Native MCP tool calls', [['ok', '✓ observed']],
        el('p', { class: 'muted', text: `Kiro's IDE agent called the REVIVE MCP server (.kiro/settings/mcp.json): list_cards, run_card, get_evidence and get_case. run_card ran the real GnuCOBOL binary and wrote this evidence file:` }),
        el('ul', null, el('li', null, el('code', { text: D.source_paths.featured }), ' ', el('button', { class: 'btn btn-ghost', type: 'button', style: 'min-height:36px;margin-left:6px', text: 'Open on Overview', onclick: () => go('overview') })),
          el('li', { class: 'muted', text: `${F.tool} · ${F.generated_at} · verdict ${F.verdict} · golden ${Object.values(F.golden || {}).filter(Boolean).length}/${Object.keys(F.golden || {}).length}` }))),
      card('Hooks', [['ok', '✓ observed'], ['no', '? partial']],
        el('ul', null,
          ...Object.entries(K.hook_runs || {}).map(([p, h]) => el('li', null, el('code', { text: 'revive-verify.kiro.hook' }), ` (fileEdited → askAgent) fired in the Kiro IDE; record ${p}: ${(h.checks || []).filter((c) => c.pass).length}/${(h.checks || []).length} checks passed (${h.utc}, redacted copy).`)),
          el('li', null, el('code', { text: 'revive-guard' }), ` (PreToolUse) received a real ${smp.hook_event_name} payload for ${blk.tool_name} and returned exit code ${blk.exit_code}: “${blk.decision}”. ${blk.ide_behaviour || ''}`),
          el('li', null, el('b', { text: 'Not yet demonstrated natively: ' }), blk.not_shown || 'a block of a protected file write', '.')),
        el('p', { class: 'run-meta', text: `Session ${smp.session_id} · ${D.source_paths.k2_sample} (user name redacted) · ${D.source_paths.k2_block}` })),
      card('Specs', [['ok', '✓ in repo']],
        el('ul', null, ['blind-defect-challenge', 'counterfactual-replay', 'forensic-case-file', 'migration-court', 'copilot-court-repair', 'universal-engine', 'evidence-selection-fix'].map((s) => el('li', null, el('code', { text: `.kiro/specs/${s}/` })))),
        el('p', { class: 'cc-note', text: 'Not all specs were written by Kiro. docs/KIRO_USAGE.md records which tool wrote each one; much of the engine was written by Claude Code and is not claimed as Kiro use.' })),
      card('Steering', [['ok', '✓ in repo']],
        el('ul', null, el('li', null, el('code', { text: '.kiro/steering/project.md' })),
          el('li', null, el('code', { text: '.kiro/steering/cobol-rules.md' }), ': verified COBOL behaviour and financial precision rules'),
          el('li', null, el('code', { text: '.kiro/steering/verification.md' }), ': verification layers and forensic verdicts'),
          el('li', null, el('code', { text: '.kiro/steering/copilot.md' }), ': evidence-only Copilot rules'))),
    ));
  })();

  // ---------- case files (Evidence Vault) ----------
  (function casefiles() {
    const sel = $('#case-select');
    caseNames.forEach((n) => { const c = D.casefiles[n]; sel.append(el('option', { value: n, text: `${c.label} · port ${c.port} · ${c.verdict}` })); });
    function render() {
      const c = D.casefiles[sel.value], body = $('#case-body'); body.replaceChildren();
      const dC = new Set(), dP = new Set();
      for (const d of (c.comparison && c.comparison.diffs) || []) { if (d.cobol_line_no) dC.add(d.cobol_line_no); if (d.python_line_no) dP.add(d.python_line_no); }
      const lines = (arr, marks) => el('div', { class: 'outlines' }, (arr || []).map((t, i) => el('div', { class: marks.has(i + 1) ? 'diff' : '', text: t || ' ' })));
      const cob = c.cobol || {}, py = c.python || {};
      body.append(
        el('p', null, el('span', { class: `v v-${c.verdict}`, text: `${(VERDICT[c.verdict] || [''])[0]} ${c.verdict}` }), ' — ', c.verdict_reason),
        el('h3', { text: 'Input records', style: 'margin-top:12px;font-size:15px' }), recordsBlock(c.input && c.input.records),
        el('div', { class: 'twocol' },
          el('div', { style: 'min-width:0' }, el('p', { class: 'out-title', text: `COBOL binary (rc ${cob.rc ?? '—'}) · sha256 ${String(cob.sha256 || '').slice(0, 16)}…` }), cob.lines ? lines(cob.lines, dC) : el('p', { class: 'out-title', text: cob.error || 'no output' })),
          el('div', { style: 'min-width:0' }, el('p', { class: 'out-title', text: `Python port · sha256 ${String(py.sha256 || '').slice(0, 16)}…` }), py.lines ? lines(py.lines, dP) : el('p', { class: 'out-title', text: py.error || 'no output' }))),
        el('h3', { text: 'Counterfactual replay', style: 'margin-top:14px;font-size:15px' }),
        el('p', { class: 'run-meta', text: `proof: ${(c.counterfactual || {}).proof || '—'} · causal rules: ${((c.counterfactual || {}).causal_rules || []).join(', ') || 'none'}` }),
        variantsTable(c.counterfactual || {}),
        el('h3', { text: 'Money differences', style: 'margin-top:14px;font-size:15px' }), moneyTable((c.financial_impact || {}).fields, 'COBOL'),
        el('p', { class: 'run-meta', style: 'margin-top:8px', text: `${c.schema} · ${c.mode} run ${c.generated_utc} · evidence/casefiles/${sel.value}` }),
        el('button', { class: 'btn btn-ghost', type: 'button', style: 'margin-top:10px', text: 'Open in Migration Court', onclick: () => { courtSelect(sel.value); go('court'); } }),
      );
    }
    sel.addEventListener('change', render);
    sel.value = M8_CASE; render();
  })();

  // ---------- manifest and footer ----------
  (function manifest() {
    const tb = $('#manifest tbody');
    for (const f of D.manifest) tb.append(el('tr', null,
      el('td', null, el('a', { href: `evidence/${f.path}`, text: f.path }), f.redacted ? el('div', { class: 'run-meta', text: `redacted copy · published sha256 ${f.published_sha256}` }) : null),
      el('td', { class: 'num', text: f.bytes.toLocaleString('en-US') }), el('td', { class: 'hash', text: f.sha256 })));
    $('#foot').textContent = `REVIVE · ${D.schema} · ${D.mode} MODE: recorded evidence, nothing on this page executes code · e2e on the real local server: ${D.e2e.all_passed ? 'all checks passed' : 'FAILED'} (${D.source_paths.e2e}). MIT licence.`;
  })();

  // ---------- shell wiring ----------
  document.querySelector('.nav').addEventListener('click', (ev) => { const b = ev.target.closest('[data-view]'); if (b) go(b.dataset.view); });
  document.querySelectorAll('[data-go-anchor]').forEach((a) => a.addEventListener('click', (ev) => { ev.preventDefault(); const [v, id] = a.dataset.goAnchor.split(':'); go(v, id); }));
  $('#tb-menu').addEventListener('click', () => sidebar(!$('#sidebar').classList.contains('open')));
  $('#tb-assistant').addEventListener('click', () => drawer($('#copilot').hidden));
  $('#copilot-close').addEventListener('click', () => drawer(false));
  $('#drawer-scrim').addEventListener('click', () => drawer(false));
  document.addEventListener('keydown', (ev) => {
    if (ev.key !== 'Escape') return;
    if (!$('#copilot').hidden) drawer(false);
    else if ($('#sidebar').classList.contains('open')) { sidebar(false); $('#tb-menu').focus(); }
  });
  window.addEventListener('popstate', route);
  window.addEventListener('hashchange', route);
  route();
})();
