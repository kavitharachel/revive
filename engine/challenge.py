"""
Blind Defect Challenge, language-independent (moved from fuzz/challenge.py; logic unchanged).

This module KNOWS the answer (the card table); engine/discover.py does not. run_card() builds an
opaque `run_port` for the card's port, hands only that to discover(), sends each minimised
discrepancy to the pair's forensic case-file engine, and returns a sealed result plus a reveal.

Cards for a pair:
  regression  - a catalogue mutant of the target port (an unintended change);
  approved    - the canonical release (every declared correction), or a FIX-<SWITCH> release that
                copies every legacy behaviour except one declared correction and keeps the
                declared refusals. Expected classes come from this table, never from the run.
"""
from __future__ import annotations

import random

from engine.discover import discover

FIX_PREFIX = 'FIX-'
SEVERITY = {'PORT_DEFECT': 3, 'UNRESOLVED': 2, 'APPROVED_DIVERGENCE': 1, 'FAITHFUL': 0}


def refusal_switches(ledger) -> frozenset:
    return frozenset(sw for sw, rules in ledger['by_switch'].items()
                     if all(ledger['by_rule'][r]['decision'] == 'REFUSE_INPUT' for r in rules))


def fix_base(ss, ledger, port: str) -> tuple[str, ...]:
    """Switches built into a FIX-<SWITCH> release: every switch except <SWITCH> and except
    REFUSE_INPUT behaviours (the declared behaviour there is to refuse)."""
    if not (isinstance(port, str) and port.startswith(FIX_PREFIX)):
        return ()
    left_out = port[len(FIX_PREFIX):]
    if left_out not in ss.order:
        raise ValueError(f'unknown port {port!r}')
    keep = refusal_switches(ledger)
    return ss.canonical([s for s in ss.order if s != left_out and s not in keep])


def card_table(pair) -> list[dict]:
    led = pair.ledger()
    legacy = pair.source_lang
    cards = [{'port': m['id'], 'kind': 'regression', 'title': f"{m['id']}: {m['name']}",
              'family': m.get('family'), 'patch': [{'old': o.strip(), 'new': n.strip()} for o, n in m['patches']],
              'equivalent': bool(m.get('equivalent')),
              'expected': 'APPROVED_DIVERGENCE' if m.get('equivalent') else 'PORT_DEFECT',
              'note': ('Equivalent mutant: the catalogue proves no input makes it behave differently from the '
                       "shipped release, so the correct answer is the shipped release's verdict (never 'caught')."
                       if m.get('equivalent') else 'Unintended change to the port.')}
             for m in pair.mutants]
    cards.append({'port': 'canonical', 'kind': 'approved', 'title': 'Release with every declared correction',
                  'expected': 'APPROVED_DIVERGENCE',
                  'note': f'{pair.port_file} as shipped: every difference from {legacy} should be declared in the ledger.',
                  'declared': sorted(led['by_rule'])})
    for sw, rules in sorted(led['by_switch'].items()):
        cards.append({'port': FIX_PREFIX + sw, 'kind': 'approved',
                      'title': f"Legacy-compatible release that corrects only {', '.join(rules)}",
                      'expected': 'APPROVED_DIVERGENCE',
                      'note': (f'Copies every {legacy} behaviour except the declared correction {", ".join(rules)} '
                               f'(switch {sw} left out). Like the shipped release it refuses malformed numeric '
                               f'fields, as the ledger declares.'),
                      'declared': rules,
                      'ledger': [led['by_rule'][r] for r in rules]})
    return cards


def deal(pair, seed: int | None = None) -> dict:
    cards = card_table(pair)
    rng = random.Random(seed) if seed is not None else random.SystemRandom()
    rng.shuffle(cards)
    return {f'card-{i + 1:02d}': c for i, c in enumerate(cards)}


def _money(case: dict) -> list[dict]:
    fi = case.get('financial_impact') or {}
    return list(fi.get('fields') or [])[:8]


def sealed_case(case: dict, label: str) -> dict:
    """A case file with everything that could identify the port removed (until the reveal)."""
    c = dict(case)
    c['port'] = 'SEALED'
    c['label'] = label
    prov = dict(c.get('provenance') or {})
    sha = dict(prov.get('sha256') or {})
    if 'port_under_test' in sha:
        sha['port_under_test'] = 'SEALED'
    prov['sha256'] = sha
    if 'shadow_sha256' in prov:
        prov['shadow_sha256'] = {k: 'SEALED' for k in prov['shadow_sha256']}
    c['provenance'] = prov
    if isinstance(c.get('python'), dict):
        c['python'] = {**c['python'], 'source': 'sealed port (in memory)'}
    cf = dict(c.get('counterfactual') or {})
    if 'port_sha256' in cf:
        cf['port_sha256'] = 'SEALED'
    if 'variants' in cf:
        cf['variants'] = [{**v, 'shadow_sha256': 'SEALED'} for v in cf['variants']]
    c['counterfactual'] = cf
    return c


def outcome(card: dict, verdict: str) -> str:
    if card.get('equivalent'):
        return {'APPROVED_DIVERGENCE': 'CORRECT (equivalent change: behaves like the shipped release; no regression)',
                'NOT_DISTINGUISHED': 'CORRECT (equivalent change: no difference found)',
                'UNRESOLVED': 'HELD FOR HUMAN REVIEW (not proven either way)',
                'PORT_DEFECT': 'FALSE ALARM (an equivalent change reported as a defect)'}.get(verdict, verdict)
    if card['kind'] == 'regression':
        return {'PORT_DEFECT': 'CORRECT (regression caught)',
                'UNRESOLVED': 'HELD FOR HUMAN REVIEW (not proven either way)',
                'APPROVED_DIVERGENCE': 'MISSED (regression mistaken for an approved correction)',
                'NOT_DISTINGUISHED': 'MISSED (no failing transaction found in the budget)'}.get(verdict, verdict)
    return {'APPROVED_DIVERGENCE': 'CORRECT (approved correction recognised)',
            'NOT_DISTINGUISHED': 'NOT TRIGGERED (the declared correction never came into play)',
            'UNRESOLVED': 'HELD FOR HUMAN REVIEW (not proven either way)',
            'PORT_DEFECT': 'FALSE ALARM (approved correction reported as a defect)'}.get(verdict, verdict)


def run_card(pair, card_id: str, card: dict, *, seed: int = 2026, on_event=None, should_stop=None,
             time_limit: float = 120.0, plan: dict | None = None) -> dict:
    emit = on_event or (lambda e: None)
    run_port = pair.run_port(card['port'])
    disc = discover(run_port, pair, seed=seed, on_event=emit, should_stop=should_stop, time_limit=time_limit,
                    plan=plan or pair.default_plan)
    cases = []
    for k, d in enumerate(disc['forwarded']):
        emit({'type': 'casefile_start', 'n': k + 1, 'of': len(disc['forwarded'])})
        cf = pair.build_case_file(d['minimal'], card['port'], f'challenge-{card_id}-{k + 1}')
        cases.append({'strategy': d['strategy'], 'why': d['why'], 'found_at_case': d['case_number'],
                      'compare_verdict': d['verdict'], 'ledger_rules_input': d['rules'],
                      'shrink': d['shrink'], 'minimal_records': d['minimal'],
                      'verdict': cf['verdict'], 'verdict_reason': cf.get('verdict_reason'),
                      'money': _money(cf), 'case_file': sealed_case(cf, f'challenge-{card_id}-{k + 1}'),
                      '_raw_case_file': cf})
        emit({'type': 'casefile_done', 'n': k + 1, 'verdict': cf['verdict']})
    verdict = max((c['verdict'] for c in cases), key=SEVERITY.get) if cases else 'NOT_DISTINGUISHED'
    sealed = {'card': card_id, 'pair': pair.id, 'verdict': verdict, 'golden': disc['golden'],
              'golden_all_pass': disc['golden_all_pass'],
              'cases_run': disc['cases_run'], 'by_strategy': disc['by_strategy'], 'cobol_runs': disc['cobol_runs'],
              'legacy_runs': disc['cobol_runs'],
              'discrepancies_found': disc['discrepancies_found'], 'stop_reason': disc['stop_reason'],
              'search_seconds': disc['seconds'],
              'cases': [{k: v for k, v in c.items() if k != '_raw_case_file'} for c in cases]}
    if not cases:
        sealed['summary'] = (f"Not distinguished from {pair.source_lang} in {disc['cases_run']} cases "
                             f"({disc['cobol_runs']} legacy runs). This is not proof that the port is correct.")
    reveal = {'card': card_id, 'pair': pair.id, 'port': card['port'], 'kind': card['kind'], 'title': card['title'],
              'expected': card['expected'], 'note': card['note'], 'patch': card.get('patch'),
              'declared': card.get('declared'), 'ledger': card.get('ledger'),
              'outcome': outcome(card, verdict)}
    return {'sealed': sealed, 'reveal': reveal, 'case_files': [c['_raw_case_file'] for c in cases]}
