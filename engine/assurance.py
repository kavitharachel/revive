"""
Migration Assurance Report (spec: migration-court R6). Built ONLY from one stored evidence file and the
pair's declared ledger. Nothing is run, nothing is estimated, no model is used.

  report = assurance.build(run_id)          # dict, schema revive.assurance/1
  html   = assurance.render_html(report)    # printable, every value escaped

Rules enforced here (and tested in tests/test_assurance.py):
  * a section with no evidence says "not run" (R6.3); it is never omitted;
  * no absolute path reaches the report (R6.4): paths are repo-relative and any other path-like
    text is replaced by "<path>";
  * the report hash covers every field except generated_utc, so one evidence file always gives one hash;
  * sealed-card identity (port id, title, kind, expected outcome) is never copied: cards are numbered.
Standard library only.
"""
from __future__ import annotations

import datetime as dt
import glob
import hashlib
import html
import json
import os
import re
from decimal import Decimal

from engine import copilot_fallback as cf
from engine import court

SCHEMA = 'revive.assurance/1'
NOT_RUN = 'not run'
ABS_PATH = re.compile(r'(?:[A-Za-z]:[\\/][^\s"\'<>|]*|/(?:Users|home|tmp|var|private|mnt)/[^\s"\'<>|]*)')
CAUSE = {'PORT_DEFECT': 'REGRESSION', 'APPROVED_DIVERGENCE': 'APPROVED_CORRECTION', 'UNRESOLVED': 'UNRESOLVED',
         'FAITHFUL': 'NO_DIFFERENCE'}
LIMITATIONS = [
    'Finite testing is never proof of correctness: "no difference found on N tested inputs" is the strongest claim made.',
    'The two legacy programs are synthetic (a GnuCOBOL invoice program and a JavaScript pricing script); no customer system was tested.',
    'No EBCDIC, COMP-3 or packed-decimal data is covered. Python is the only target language.',
    'Business impact is read from the two real outputs of the listed inputs. It is not an estimate for any population.',
    'Known blind-spot classes: a regression that re-creates a declared legacy defect (M21 / JM12 class) can be ruled an '
    'approved correction; a defect that only shows after a truncated run (M19 / JM3 class) is held for review.',
]


class AssuranceError(ValueError):
    pass


def redact(value):
    """Replace absolute-path-like text anywhere in a JSON-like value."""
    if isinstance(value, str):
        return ABS_PATH.sub('<path>', value)
    if isinstance(value, list):
        return [redact(v) for v in value]
    if isinstance(value, dict):
        return {k: redact(v) for k, v in value.items()}
    return value


def _sha(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()


def _flatten(doc: dict) -> list[dict]:
    """Every stored case, numbered, with no sealed identity."""
    out = []
    if isinstance(doc.get('cards'), list):
        for i, card in enumerate(doc['cards'], 1):
            for j, c in enumerate(card.get('cases') or [], 1):
                out.append(_case(c, f'card {i} case {j}', card_verdict=card.get('verdict')))
        return out
    if isinstance(doc.get('cases'), list):
        for j, c in enumerate(doc['cases'], 1):
            out.append(_case(c, f'case {j}', card_verdict=doc.get('verdict')))
        return out
    if isinstance(doc.get('input'), dict) and 'verdict' in doc:
        fin = doc.get('financial_impact') or {}
        cfa = doc.get('counterfactual') or {}
        out.append({'ref': 'case 1', 'verdict': doc.get('verdict'), 'reason': doc.get('verdict_reason'),
                    'rules': [r.get('rule') for r in doc.get('detected_rules', [])],
                    'records': doc['input'].get('records') or [],
                    'money': cf._money(fin.get('fields')) if fin.get('observed') else [],
                    'proof': cfa.get('proof'), 'causal_rules': cfa.get('causal_rules') or [],
                    'approvals': doc.get('approvals') or [],
                    'legacy_sha256': (doc.get('cobol') or {}).get('sha256'),
                    'port_sha256': (doc.get('python') or {}).get('sha256')})
    return out


def _case(c: dict, ref: str, card_verdict=None) -> dict:
    return {'ref': ref, 'verdict': c.get('verdict') or card_verdict, 'reason': c.get('verdict_reason'),
            'rules': c.get('ledger_rules_input') or [], 'records': c.get('minimal_records') or [],
            'money': cf._money(c.get('money')), 'proof': c.get('proof'),
            'causal_rules': c.get('causal_rules') or [], 'approvals': c.get('approvals') or [],
            'legacy_sha256': None, 'port_sha256': None}


def _minimisation(doc: dict) -> list[dict]:
    """Per stored case of a single-run file: records before and after minimisation and the legacy-oracle runs it
    took, exactly as recorded. Aggregate (multi-card) files give []."""
    if isinstance(doc.get('cards'), list) or not isinstance(doc.get('cases'), list):
        return []
    out = []
    for j, c in enumerate(doc['cases'], 1):
        s = c.get('shrink') if isinstance(c.get('shrink'), dict) else None
        if s:
            out.append({'ref': f'case {j}', 'from_records': s.get('from_records'), 'to_records': s.get('to_records'),
                        'oracle_runs': s.get('oracle_runs')})
    return out


def _pair_id(doc: dict) -> str | None:
    if doc.get('pair'):
        return doc['pair']
    if isinstance(doc.get('input'), dict) and doc.get('schema', '').startswith('revive.casefile'):
        return 'cobol-python'
    return None


def _contract(pair_id: str | None):
    if not pair_id:
        return {'status': NOT_RUN, 'reason': 'the evidence file does not name its migration pair', 'rules': []}
    from engine.pairs import get_pair
    entries = get_pair(pair_id).ledger()['ledger']['entries']
    rules = [{'rule': e.get('rule'), 'decision': e.get('decision'), 'title': e.get('title'),
              'legacy_behaviour': e.get('legacy_behaviour') or e.get('cobol_behaviour'),
              'approved_port_behaviour': e.get('approved_port_behaviour')} for e in entries]
    return {'status': 'recorded', 'source': 'declared fixes ledger of the pair (declared before testing)',
            'rules': rules}


LIVE_SOURCE = 'this page session (live engine result, not saved)'


def build(run_id, doc=None) -> dict:
    """Assurance report for one evidence run (a run id from the evidence index).

    `doc` is for a LIVE session result held in server memory: the report is then labelled LIVE and its
    evidence path says it was not saved. A doc is never read from a path."""
    if doc is not None:
        if not isinstance(run_id, str) or not run_id.startswith('session-') or not isinstance(doc, dict):
            raise AssuranceError('a live document needs a session run id')
        path = None
    else:
        try:
            path, doc = cf._load(run_id)
        except cf.BadRequest as e:
            raise AssuranceError(str(e))
    cases = _flatten(doc)
    pair_id = _pair_id(doc)
    hashes = doc.get('hashes') if isinstance(doc.get('hashes'), dict) else None
    prov = (doc.get('provenance') or {}).get('sha256') if isinstance(doc.get('provenance'), dict) else None
    if not hashes and prov:
        hashes = {k: v for k, v in prov.items() if len(str(v)) == 64}
    if not hashes and cases and cases[0].get('legacy_sha256'):
        hashes = {'legacy output': cases[0]['legacy_sha256'], 'port output': cases[0].get('port_sha256')}
    verdicts = [c['verdict'] for c in cases]
    rulings = [CAUSE.get(v, 'UNRESOLVED') for v in verdicts]
    covered = sorted({r for c in cases for r in c['rules'] if r})
    ledger = _contract(pair_id)
    declared = [r['rule'] for r in ledger['rules']]
    untested = [r for r in declared if r not in covered]
    verification = {'status': 'recorded' if (cases or doc.get('cards')) else NOT_RUN,
                    'seed': doc.get('seed'), 'plan': doc.get('plan'), 'cases_stored': len(cases),
                    'cards_recorded': doc.get('cards_recorded'), 'cases_run': doc.get('cases_run'),
                    'discrepancies_found': doc.get('discrepancies_found'), 'tally': doc.get('tally'),
                    'complete': doc.get('complete'),
                    # read-only copies of what the run itself recorded (2026-12-03); None when the file has no such field
                    'golden': doc.get('golden') if isinstance(doc.get('golden'), dict) else None,
                    'golden_all_pass': doc.get('golden_all_pass'),
                    'legacy_runs': doc.get('cobol_runs'), 'by_strategy': doc.get('by_strategy'),
                    'minimisation': _minimisation(doc),
                    'wording': (f'{len(cases)} stored discrepancy case(s) from this run. '
                                'Inputs on which nothing differed are not listed and prove nothing.')}
    counter = {'status': 'recorded' if cases else NOT_RUN,
               'cases': [{'ref': c['ref'], 'verdict': c['verdict'], 'money': c['money'],
                          'untrusted_data': {'minimal_records': c['records'], 'verdict_reason': c['reason']}}
                         for c in cases[:30]],
               'truncated': max(0, len(cases) - 30)}
    approved = [c for c in cases if c['verdict'] == 'APPROVED_DIVERGENCE']
    corrections = {'status': 'recorded' if approved else NOT_RUN,
                   'cases': [{'ref': c['ref'], 'rules': c['rules'], 'proof': c['proof'],
                              'causal_rules': c['causal_rules'],
                              'untrusted_data': {'approvals': [{'rule': a.get('rule'), 'decision': a.get('decision')}
                                                               for a in c['approvals']]}} for c in approved[:30]]}
    unresolved = [c for c in cases if c['verdict'] == 'UNRESOLVED']
    risks = {'status': 'recorded', 'unresolved_cases': [c['ref'] for c in unresolved],
             'ledger_rules_without_an_exercising_case_in_this_run': untested if ledger['rules'] else NOT_RUN,
             'blind_spot_classes': LIMITATIONS[-1]}
    repair = {'status': NOT_RUN, 'reason': 'no recorded repair run for this migration pair'}
    if pair_id:
        from engine import loop
        rr = next((r for r in loop.recorded_repairs() if r['pair'] == pair_id), None)
        if rr:
            repair = {'status': 'recorded', 'scope': 'pair level: the recorded run on every regression card of the pair, '
                                                     'not on this case',
                      'run_id': rr['run_id'], 'evidence_path': rr['evidence_path'], 'cards': len(rr['results']),
                      'tally': rr['tally'], 'reverify_seed': rr['reverify_seed'],
                      'reason': 'A repair is only a proposal checked by an independent reverifier; release always '
                                'needs a human decision.'}
    reproduce = doc.get('reproduce') or doc.get('command')
    if not reproduce:
        if isinstance(doc.get('input'), dict):
            reproduce = 'rebuild this case file from its stored input with engine.casefile.build_case_file'
        else:
            reproduce = 'python scripts\\challenge_all.py --pair %s' % (pair_id or '<pair>')
    release = court.release_ruling(rulings) if cases else NOT_RUN
    body = {
        'schema': SCHEMA, 'run_id': run_id, 'evidence_path': cf._rel(path) if path else LIVE_SOURCE, 'pair': pair_id,
        'mode': 'REPLAY' if path else 'LIVE', 'release_ruling': release,
        'release_wording': (court.CLEAR_WORDING if release == 'CLEAR' else
                            'Release is never approved automatically; a human decides.'),
        'identity': {'sha256': hashes if hashes else NOT_RUN,
                     'code_fingerprint': doc.get('code_fingerprint') or doc.get('fingerprint_sha256') or NOT_RUN,
                     'evidence_utc': doc.get('generated_at') or doc.get('utc') or doc.get('generated_utc') or NOT_RUN},
        'business_contract': ledger, 'verification': verification, 'counterexamples': counter,
        'approved_corrections': corrections, 'unresolved_risks': risks, 'repair': repair,
        'reproduce': str(reproduce), 'limitations': LIMITATIONS,
    }
    body = redact(body)
    body['report_sha256'] = _sha(body)
    body['generated_utc'] = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')   # not hashed
    return body


def _kv(rows) -> str:
    return '<table>' + ''.join(f'<tr><th>{html.escape(str(k))}</th><td>{html.escape(str(v))}</td></tr>'
                               for k, v in rows) + '</table>'


def render_html(r: dict) -> str:
    e = html.escape
    parts = [f'<!doctype html><meta charset="utf-8"><title>REVIVE assurance report - {e(r["run_id"])}</title>',
             '<style>body{font:15px/1.5 system-ui,sans-serif;max-width:60rem;margin:2rem auto;color:#111}'
             'th{text-align:left;padding-right:1rem;vertical-align:top}pre{background:#f4f4f4;padding:.5rem;'
             'overflow:auto}h2{border-bottom:1px solid #999}</style>',
             f'<h1>Migration assurance report</h1><p>Run <code>{e(r["run_id"])}</code> ({e(r["mode"])}: '
             f'<code>{e(r["evidence_path"])}</code>), pair <b>{e(str(r["pair"]))}</b>. Release ruling: '
             f'<b>{e(str(r["release_ruling"]))}</b>. {e(r["release_wording"])}</p>',
             '<h2>Identity</h2>' + _kv([('SHA-256', json.dumps(r['identity']['sha256'])),
                                        ('Code fingerprint', r['identity']['code_fingerprint']),
                                        ('Evidence time', r['identity']['evidence_utc'])]),
             '<h2>Business contract (declared before testing)</h2>']
    c = r['business_contract']
    parts.append(f'<p>{e(c["status"])}</p>' if not c['rules'] else '<table>' + ''.join(
        f'<tr><th>{e(str(x["rule"]))}</th><td>{e(str(x["decision"]))}: {e(str(x["legacy_behaviour"]))}</td></tr>'
        for x in c['rules']) + '</table>')
    v = r['verification']
    parts.append('<h2>Verification</h2>' + _kv([(k, json.dumps(val)) for k, val in v.items()]))
    parts.append('<h2>Counterexamples</h2>')
    cx = r['counterexamples']
    if cx['status'] == NOT_RUN:
        parts.append('<p>not run</p>')
    for x in cx['cases']:
        parts.append(f'<h3>{e(x["ref"])}: {e(str(x["verdict"]))}</h3>'
                     f'<pre>{e(json.dumps(x["untrusted_data"], indent=1))}</pre>'
                     f'<pre>{e(json.dumps(x["money"], indent=1))}</pre>')
    parts.append('<h2>Approved corrections</h2>')
    ac = r['approved_corrections']
    parts.append('<p>not run</p>' if ac['status'] == NOT_RUN else
                 ''.join(f'<p>{e(x["ref"])}: rules {e(str(x["rules"]))}, replay proof {e(str(x["proof"]))}</p>'
                         for x in ac['cases']))
    parts.append('<h2>Unresolved risks</h2><pre>' + e(json.dumps(r['unresolved_risks'], indent=1)) + '</pre>')
    parts.append('<h2>Repair</h2><p>' + e(r['repair']['status']) + ': ' + e(r['repair']['reason']) + '</p>'
                 + ('<pre>' + e(json.dumps({k: v for k, v in r['repair'].items() if k not in ('status', 'reason')},
                                           indent=1)) + '</pre>' if r['repair']['status'] == 'recorded' else ''))
    parts.append('<h2>Reproduce</h2><pre>' + e(r['reproduce']) + '</pre>')
    parts.append('<h2>Limitations</h2><ul>' + ''.join(f'<li>{e(x)}</li>' for x in r['limitations']) + '</ul>')
    parts.append(f'<p>Report SHA-256: <code>{e(r["report_sha256"])}</code></p>')
    return '\n'.join(parts)
