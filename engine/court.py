"""
Migration Court (spec: migration-court R4, copilot-court-repair R2).

The Court tries ONE case: an input on which a port and the real legacy program differ. It re-runs the
case through the pair's shared case-file engine (real legacy run, isolated port + counterfactual
shadows, engine/verdict.py unchanged) and arranges the result as a docket:

  docket        the input, both real outputs (hashes), money deltas read from those outputs
  prosecution   facts supporting REGRESSION
  defence       every counterfactual replay attempt; admissible only if it reproduces the legacy
                output byte for byte (that rule lives in engine/verdict.py, not here)
  bench         the ruling = the existing verdict, mapped 1:1

The Court never reads the card table, the mutant catalogue or sealed-card identity. Callers pass a
port id (a handle) and receive a record in which the port is shown as SEALED.
Standard library only; no network, no model.
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import re

SCHEMA = 'revive.court/1'
RULING = {'PORT_DEFECT': 'REGRESSION', 'APPROVED_DIVERGENCE': 'APPROVED_CORRECTION',
          'UNRESOLVED': 'UNRESOLVED', 'FAITHFUL': 'NO_DIFFERENCE'}
RELEASE_ORDER = ('BLOCK', 'HOLD', 'APPROVE', 'CLEAR')
CLEAR_WORDING = 'no difference found on the tested inputs - not proof of correctness'
STANDARD = ('byte-exact counterfactual replay of the legacy output is required for APPROVED_CORRECTION; '
            'a difference no declared behaviour reproduces is a REGRESSION')
REJECT_PREFIX = 'RecordFormatError:'

# R2.6 refusal obligation (K6). Pre-registered in docs/reviews/K6-protocol.md. Stays False unless the
# experiment evidence (evidence/refusal-obligation-*.json) shows 0 false alarms on every approved and
# equivalent build on all three seeds. engine/verdict.py is never changed by this rule.
REFUSAL_OBLIGATION = False


def sha(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()


def ruling_from_verdict(engine_verdict: str) -> str:
    """The bench maps the unchanged engine verdict 1:1 (CCR-R2.4). Unknown verdicts are UNRESOLVED."""
    return RULING.get(engine_verdict, 'UNRESOLVED')


def refusal_breach(cf: dict, refuse_rules) -> list[str]:
    """REFUSE_INPUT rules that the case's input triggers while the port did NOT refuse it.

    The ledger declares that such inputs must be refused; a release that processes them breaches its
    contract even when counterfactual replay can reproduce the legacy output."""
    detected = [r.get('rule') for r in cf.get('detected_rules') or []]
    hit = [r for r in detected if r in set(refuse_rules)]
    port_error = str((cf.get('python') or {}).get('error') or '')
    return hit if hit and not port_error.startswith(REJECT_PREFIX) else []


def obligation_ruling(cf: dict, refuse_rules, enabled: bool | None = None) -> tuple[str, list[str]]:
    """(ruling, breached rules) for a case file with the refusal obligation applied when enabled."""
    base = ruling_from_verdict(cf.get('verdict'))
    on = REFUSAL_OBLIGATION if enabled is None else enabled
    if not on or base == 'REGRESSION':
        return base, []
    breached = refusal_breach(cf, refuse_rules)
    return ('REGRESSION', breached) if breached else (base, [])


def release_ruling(rulings: list[str]) -> str:
    """BLOCK if any REGRESSION, else HOLD if any UNRESOLVED, else APPROVE if any APPROVED_CORRECTION,
    else CLEAR."""
    if 'REGRESSION' in rulings:
        return 'BLOCK'
    if 'UNRESOLVED' in rulings:
        return 'HOLD'
    if 'APPROVED_CORRECTION' in rulings:
        return 'APPROVE'
    return 'CLEAR'


def from_case_file(cf: dict) -> dict:
    """Arrange a case file (schema revive.casefile/2) as a court record. Pure and deterministic:
    the same case file always gives the same record and the same record_sha256."""
    cfact = cf.get('counterfactual') or {}
    legacy, port = cf.get('cobol') or {}, cf.get('python') or {}
    fin = cf.get('financial_impact') or {}
    verdict = cf.get('verdict')
    ruling = ruling_from_verdict(verdict)
    attempts = [{'switch_set': v.get('key'), 'reproduces_legacy_byte_for_byte': bool(v.get('matches_cobol')),
                 'port_error': v.get('error'), 'shadow_sha256': v.get('shadow_sha256')}
                for v in cfact.get('variants', [])]
    reproduced = [a['switch_set'] for a in attempts if a['reproduces_legacy_byte_for_byte'] and a['switch_set'] != 'PORT']
    rules = [r.get('rule') for r in cf.get('detected_rules', [])]
    docket = {
        'input_sha256': (cf.get('input') or {}).get('sha256'),
        'record_count': len((cf.get('input') or {}).get('records') or []),
        'legacy_sha256': legacy.get('sha256'), 'port_sha256': port.get('sha256'),
        'legacy_error': legacy.get('error'), 'port_error': port.get('error'),
        'declared_rules_triggered': rules,
        'money': list(fin.get('fields') or []) if fin.get('observed') else [],
        'money_observed': bool(fin.get('observed')),
        'money_basis': 'Read from the two real outputs of this one input; not an estimate for any population.',
    }
    docket['docket_id'] = 'D-' + sha({k: docket[k] for k in ('input_sha256', 'legacy_sha256', 'port_sha256')})[:12]
    prosecution = {
        'claim': 'REGRESSION' if ruling == 'REGRESSION' else 'none sustained',
        'outputs_differ': (cf.get('comparison') or {}).get('verdict') != 'MATCH',
        'difference_categories': (cf.get('comparison') or {}).get('categories'),
        'covering_declared_rule': bool(cfact.get('causal_rules')),
        'replay_attempts_failed': sum(1 for a in attempts if not a['reproduces_legacy_byte_for_byte']),
        'replay_attempts_total': len(attempts),
    }
    defence = {
        'admissible': ruling == 'APPROVED_CORRECTION' and cfact.get('proof') in ('PROVEN', 'PARTIAL_PROVEN'),
        'proof': cfact.get('proof'), 'causal_rules': cfact.get('causal_rules') or [],
        'causal_switches': cfact.get('causal_switches') or [], 'reproducing_switch_sets': reproduced,
        'attempts': attempts,
        'rule': 'A defence is admissible only if counterfactual replay reproduces the legacy output byte for byte.',
    }
    bench = {'verdict': verdict, 'ruling': ruling, 'reason': cf.get('verdict_reason'),
             'engine': 'engine/verdict.py (unchanged)', 'approvals': cf.get('approvals') or []}
    rec = {'schema': SCHEMA, 'pair': cf.get('pair'), 'port': 'SEALED', 'docket': docket,
           'prosecution': prosecution, 'defence': defence, 'bench': bench, 'ruling': ruling,
           'standard': STANDARD, 'engine_verdict': verdict,
           'release_ruling': release_ruling([ruling]),
           'untrusted_data': {'minimal_records': list((cf.get('input') or {}).get('records') or []),
                              'legacy_lines': legacy.get('lines'), 'port_lines': port.get('lines')}}
    # 'standard' is a constant and 'engine_verdict' repeats bench.verdict: both are left out of the hash so
    # record hashes stored in evidence/court-*.json before they were added still reproduce.
    rec['record_sha256'] = sha({k: v for k, v in rec.items() if k not in ('standard', 'engine_verdict')})
    return rec


ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
EVIDENCE = os.path.join(ROOT, 'evidence')
NAME_RE = re.compile(r'^[A-Za-z0-9._-]{1,120}$')


def _rel(p: str) -> str:
    return os.path.relpath(p, ROOT).replace('\\', '/')


def _read(p: str) -> dict:
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def recorded_runs() -> list[dict]:
    """evidence/court-<pair>-<UTC>.json written by scripts/court_all.py. Summaries only: the sealed port
    handle of each card is NOT returned, cards are numbered in the order they were tried."""
    out = []
    for p in sorted(glob.glob(os.path.join(EVIDENCE, 'court-*.json'))):
        try:
            d = _read(p)
        except (OSError, ValueError):
            continue
        if d.get('schema') != 'revive.court-run/1':
            continue
        out.append({'run_id': os.path.splitext(os.path.basename(p))[0], 'pair': d.get('pair'),
                    'evidence_path': _rel(p), 'recorded_run': d.get('recorded_run'),
                    'cards_tried': d.get('cards_tried'), 'agree': d.get('agree'),
                    'disagree': len(d.get('disagree') or []), 'generated_utc': d.get('generated_utc'),
                    'cards': [{'card_no': i + 1, 'recorded_verdict': r.get('recorded_verdict'),
                               'court_equivalent_verdict': r.get('court_equivalent_verdict'),
                               'court_release_ruling': r.get('court_release_ruling'), 'agrees': r.get('agrees'),
                               'case_rulings': r.get('case_rulings')} for i, r in enumerate(d.get('results') or [])]})
    best = {}
    for r in out:   # keep the run that tried the most cards for each pair; the newest wins a tie
        k = r['pair']
        if k not in best or (r['cards_tried'], r['run_id']) >= (best[k]['cards_tried'], best[k]['run_id']):
            best[k] = r
    return [best[k] for k in sorted(best)]


def case_files() -> list[dict]:
    out = []
    for p in sorted(glob.glob(os.path.join(EVIDENCE, 'casefiles', '*.json'))):
        try:
            d = _read(p)
        except (OSError, ValueError):
            continue
        if 'verdict' in d:
            out.append({'case_id': os.path.splitext(os.path.basename(p))[0], 'verdict': d['verdict'],
                        'ruling': RULING.get(d['verdict'], 'UNRESOLVED'), 'evidence_path': _rel(p)})
    return out


def stored_case(case_id) -> dict:
    """Court record for one stored case file (read-only replay; nothing is executed)."""
    if not isinstance(case_id, str) or not NAME_RE.match(case_id):
        raise ValueError('case id has an invalid form')
    known = {c['case_id']: c for c in case_files()}
    if case_id not in known:
        raise ValueError('case id is not in the case-file index')
    rec = from_case_file(_read(os.path.join(ROOT, known[case_id]['evidence_path'])))
    rec['mode'] = 'REPLAY'
    rec['run_id'] = case_id
    rec['evidence_path'] = known[case_id]['evidence_path']
    return rec


def _money_deltas(fields) -> list[dict]:
    return [{'field': x.get('field'), 'legacy': x.get('legacy', x.get('cobol')), 'port': x.get('port'),
             'port_minus_legacy': x.get('delta_port_minus_legacy', x.get('delta_port_minus_cobol'))}
            for x in (fields or [])]


def try_case(case: dict, pair_id: str) -> dict:
    """Court record for ONE recorded challenge case (an entry of challenge-results-*.json `cards[].cases[]`).

    Pure and deterministic: nothing is executed, the same case always gives the same record. The ruling is
    the 1:1 mapping of the engine verdict that was recorded when the case was built by engine/verdict.py.
    A live re-trial (real legacy run + counterfactual replay) is retry_case(); scripts/court_all.py uses it."""
    if not isinstance(case, dict) or 'verdict' not in case:
        raise ValueError('case must be one recorded challenge case with a verdict')
    if not isinstance(pair_id, str) or not NAME_RE.match(pair_id):
        raise ValueError('pair id has an invalid form')
    verdict = case['verdict']
    ruling = ruling_from_verdict(verdict)
    records = list(case.get('minimal_records') or [])
    rules = list(case.get('ledger_rules_input') or [])
    money = _money_deltas(case.get('money'))
    input_sha = hashlib.sha256(('\n'.join(records) + '\n').encode('utf-8')).hexdigest()
    prosecution = [{'fact': 'the port and the real legacy program produce different output for this input'}]
    defence = []
    if ruling == 'REGRESSION':
        prosecution.append({'fact': 'no declared legacy behaviour, replayed on the port, reproduced the legacy '
                                    'output byte for byte'})
        if not rules:
            prosecution.append({'fact': 'the input triggers no declared ledger rule'})
    elif ruling == 'APPROVED_CORRECTION':
        defence.append({'fact': 'the difference is explained by a declared correction (byte-exact replay, or a '
                                'declared refusal / no-oracle rule)', 'rules_in_input': rules, 'byte_exact': True})
    elif ruling == 'UNRESOLVED':
        defence.append({'fact': 'the replay could neither prove nor exclude a declared behaviour; held for a '
                                'human', 'byte_exact': False})
    rec = {'schema': SCHEMA, 'mode': 'REPLAY', 'pair': pair_id, 'port': 'SEALED',
           'docket': 'D-' + sha({'pair': pair_id, 'input_sha256': input_sha, 'verdict': verdict})[:12],
           'input_sha256': input_sha, 'counterexample': records, 'money_deltas': money, 'rules_triggered': rules,
           'prosecution': prosecution, 'defence': defence, 'ruling': ruling, 'standard': STANDARD,
           'engine_verdict': verdict, 'release_ruling': release_ruling([ruling]), 'appeals': [],
           'untrusted_data': {'verdict_reason': case.get('verdict_reason')}}
    rec['record_sha256'] = sha(rec)
    return rec


def retry_case(pair, records: list[str], port: str = 'canonical', label: str | None = None) -> dict:
    """Re-try a case LIVE through the real engines and return the court record plus the generated time."""
    cf = pair.build_case_file(list(records), port, label)
    rec = from_case_file(cf)
    rec['generated_utc'] = cf.get('generated_utc')   # the only non-deterministic field; excluded from the hash
    return rec


def try_docket(pair, cases: list[dict], port: str = 'canonical', label: str | None = None) -> dict:
    """Re-try every case of one build live and give the release ruling."""
    recs = [retry_case(pair, c['minimal_records'], port, f'{label or "court"}-{i + 1}') for i, c in enumerate(cases)]
    return {'schema': SCHEMA + '-docket', 'pair': pair.id, 'cases': recs,
            'release_ruling': release_ruling([r['ruling'] for r in recs]),
            'wording': CLEAR_WORDING if not recs else None}
