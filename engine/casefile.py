"""
Forensic case file for any migration pair, on the shared engine:
real legacy run -> isolated port + shadows (engine/shadow_worker.py) -> counterfactual replay
(engine/replay.py) -> verdict (engine/verdict.py, rule sets from the pair's ledger).

(The COBOL pair keeps fuzz/casefile.py, which uses the same replay and verdict code and writes the
bundle format its 12 committed evidence files were made with.)
"""
from __future__ import annotations

import datetime as dt
import hashlib
import os
import platform

from engine import replay
from engine.compare import money_fields
from engine.shadow_worker import run_variants
from engine.verdict import forensic_verdict, rule_sets

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SCHEMA = 'revive.casefile/2'


def _sha_text(lines):
    return None if lines is None else hashlib.sha256(('\n'.join(lines) + '\n').encode('utf-8')).hexdigest()


def _sha_file(rel):
    try:
        with open(os.path.join(ROOT, rel), 'rb') as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def build_case_file(pair, records: list[str], port: str = 'canonical', label: str | None = None) -> dict:
    started = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    with pair.oracle() as o:
        src = o.run(records)
    detected = pair.rules_of(records, None)
    runner = lambda jobs, port, timeout: run_variants(pair.id, jobs, port=port, timeout=timeout)  # noqa: E731
    proof = replay.replay_cases(pair.switches, runner, [{'records': records, 'cobol': src, 'rules': detected}],
                                port=port)[0]
    port_lines = proof.pop('port_lines')
    port_res = {'lines': port_lines, 'error': proof.get('port_error')}
    for r in pair.rules_of(records, port_lines):
        if r not in detected:
            detected.append(r)
    if proof.get('proof') in ('PROVEN', 'PARTIAL_PROVEN'):
        proof['causal_rules'] = pair.switches.rules_of(proof['causal_switches'], detected)
    cmp = pair.classify(src, port_res)
    led = pair.ledger()
    rs = rule_sets(led)
    verdict, reason = forensic_verdict(cmp['verdict'], port_res['error'], proof, detected, **rs,
                                       legacy=pair.source_lang)
    approvals = []
    if verdict == 'APPROVED_DIVERGENCE':
        why = list(proof.get('causal_rules') or [])
        if proof.get('proof') in ('NO_ORACLE', 'PARTIAL_PROVEN'):
            why += [r for r in detected if r in rs['no_oracle']]
        if proof.get('proof') == 'REFUSAL_ONLY':
            why += [r for r in detected if r in rs['refuse']]
        approvals = [{'rule': r, 'title': led['by_rule'][r].get('title'), 'decision': led['by_rule'][r]['decision'],
                      'record': led['by_rule'][r].get('approval')} for r in dict.fromkeys(why) if r in led['by_rule']]
    sw = pair.switches.switches
    return {
        'schema': SCHEMA, 'mode': 'LIVE', 'generated_utc': started, 'label': label, 'pair': pair.id,
        'port': port, 'input': {'records': list(records), 'sha256': _sha_text(records)},
        'cobol': {'mode': 'LIVE', 'language': pair.source_lang, 'source': pair.source_file,
                  'error': src.get('error'), 'lines': src.get('lines'), 'sha256': _sha_text(src.get('lines'))},
        'python': {'mode': 'LIVE', 'language': pair.target_lang,
                   'source': pair.port_file if port == 'canonical' else f'{pair.port_file} + {port} (in memory)',
                   'error': port_res['error'], 'lines': port_lines, 'sha256': _sha_text(port_lines)},
        'comparison': {'verdict': cmp['verdict'], 'categories': cmp['categories'], 'diffs': cmp['diffs'],
                       'detail': cmp.get('detail')},
        'detected_rules': [{'rule': r, 'title': led['by_rule'].get(r, {}).get('title')} for r in detected],
        'counterfactual': {
            'proof': proof.get('proof'), 'causal_switches': proof.get('causal_switches', []),
            'causal_rules': proof.get('causal_rules', []), 'reproduced_by': proof.get('reproduced_by'),
            'detected_switches': proof.get('detected_switches', []), 'variants': proof.get('variants', []),
            'worker_error': proof.get('worker_error'),
            'switches': {s: {'rules': sw[s]['rules'], 'title': sw[s]['title'], 'cobol': sw[s].get('legacy')}
                         for s in proof.get('causal_switches', [])},
        },
        'verdict': verdict, 'verdict_reason': reason, 'approvals': approvals,
        'financial_impact': ({'observed': True, 'basis': 'Read from the two outputs of this run.',
                              'fields': money_fields(cmp['diffs'])}
                             if src.get('lines') is not None and port_lines is not None else
                             {'observed': False, 'fields': [],
                              'reason': 'One side produced no complete output; no amount can be compared.'}),
        'provenance': {
            'sha256': {pair.source_file: _sha_file(pair.source_file), pair.port_file: _sha_file(pair.port_file),
                       'port_under_test': proof.get('port_sha256')},
            'shadow_sha256': {v['key']: v['shadow_sha256'] for v in proof.get('variants', []) if v.get('shadow_sha256')},
            'python': platform.python_version(), 'legacy_runtime': pair.runtime_version(),
            'runner': 'engine/shadow_worker.py (python -I, separate process, timeout)',
        },
    }
