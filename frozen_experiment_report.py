"""
Read-only report of the frozen K6 experiment (docs/reviews/K6-holdout-protocol.md).

This module lives OUTSIDE engine/, fuzz/, pairs/ and server.py on purpose. Those packages deal the cards and run the
challenge, and tests/test_k6_holdout.py forbids them from mentioning the held-out material at all. Only the
Assurance API route calls this module, and it only displays stored historical evidence. Nothing here is imported
by the discovery engine, the dealer or the challenge runner, and nothing here runs anything.
Standard library only.
"""
from __future__ import annotations

import glob
import hashlib
import json
import os

from engine import copilot_fallback as cf

NOT_RUN = 'not run'
SECTION = 'holdout'          # value of ?section= on /api/assurance that selects this report


def _pct(n: int, d: int) -> str | None:
    from decimal import Decimal
    return f'{Decimal(n) * 100 / Decimal(d):.1f}' if d else None


def section(name: str) -> dict:
    """Report for ?section=<name>. Unknown names are a 400 (ValueError) in the server."""
    if name != SECTION:
        raise ValueError('unknown assurance section')
    return results()


def results(evidence_dir: str | None = None) -> dict:
    """Frozen K6 hold-out experiment, read from the newest evidence/k6-holdout-summary-*.json and the per-pair
    files it names. Every count and rate is recomputed here from the per-pair rows; nothing is run and no number
    is typed in. Read-only."""
    ev = evidence_dir or cf.EVIDENCE
    root = os.path.dirname(os.path.abspath(ev))
    rel = lambda p: os.path.relpath(p, root).replace('\\', '/')  # noqa: E731
    summaries = sorted(glob.glob(os.path.join(ev, 'k6-holdout-summary-2*.json')))
    base = {'schema': 'revive.holdout/1', 'kind': 'HELD_OUT',
            'distinct_from': ('Not the Blind Challenge results (that deck was used while the engine was tuned) and not '
                              'the mutation-suite score (which measures this repository\'s own tests).'),
            'protocol': 'docs/reviews/K6-holdout-protocol.md'}
    if not summaries:
        return {**base, 'status': NOT_RUN, 'reason': 'no evidence/k6-holdout-summary-*.json file'}
    spath = summaries[-1]
    with open(spath, encoding='utf-8') as f:
        summ = json.load(f)
    pairs = []
    for pid, fp in sorted((summ.get('files') or {}).items()):
        full = os.path.normpath(os.path.join(root, fp))
        if os.path.normcase(os.path.dirname(full)) != os.path.normcase(os.path.normpath(ev)) or not os.path.isfile(full):
            pairs.append({'pair': pid, 'status': NOT_RUN, 'reason': 'per-pair file named by the summary is missing'})
            continue
        with open(full, encoding='utf-8') as f:
            d = json.load(f)
        rows = d.get('rows') or []
        hold = [r for r in rows if r.get('kind') == 'holdout' and r.get('status') == 'RUN']
        ctrl = [r for r in rows if r.get('kind') == 'control' and r.get('status') == 'RUN']
        n, c_off, c_on = len(hold), sum(1 for r in hold if r.get('caught_off')), sum(1 for r in hold if r.get('caught_on'))
        pairs.append({
            'pair': pid, 'status': 'recorded', 'evidence_path': rel(full), 'complete': d.get('complete'),
            'seeds': d.get('seeds'), 'time_limit_seconds': d.get('time_limit_seconds'),
            'mutants': len({r.get('id') for r in hold}), 'runs': n,
            'invalid_runs': sum(1 for r in rows if r.get('status') == 'INVALID'),
            'caught_without_rule': c_off, 'caught_with_rule': c_on,
            'detection_rate_percent_without_rule': _pct(c_off, n), 'detection_rate_percent_with_rule': _pct(c_on, n),
            'golden_tests_would_ship': sum(1 for r in hold if r.get('golden_all_pass')),
            'control_runs': len(ctrl), 'control_false_alarms_with_rule': sum(1 for r in ctrl if r.get('release_on') == 'BLOCK'),
            'control_false_alarms_without_rule': sum(1 for r in ctrl if r.get('release_off') == 'BLOCK'),
            'catalogue_sha256': d.get('catalogue_sha256')})
    rec = [p for p in pairs if p['status'] == 'recorded']
    tot = lambda k: sum(p[k] for p in rec)  # noqa: E731
    now_sha = None
    cat = os.path.join(root, 'mutations', 'holdout.py')
    if os.path.isfile(cat):
        with open(cat, 'rb') as f:
            now_sha = hashlib.sha256(f.read()).hexdigest()
    seeds = sorted({s for p in rec for s in (p['seeds'] or [])})
    limits = [f"{tot('mutants') if rec else 0} hold-out mutants of two small synthetic programs, {len(seeds)} seeds, one search "
              'budget per run. No statement is made about other programs.',
              'The refusal-obligation rule stays disabled in engine/court.py; "with rule" rows show what it would have done.',
              'A detection rate here is caught runs divided by hold-out runs (mutant x seed), not by distinct mutants.']
    return {**base, 'status': 'recorded', 'summary_path': rel(spath), 'complete': summ.get('complete'),
            'decision': summ.get('decision'), 'decision_reason': summ.get('reason'), 'decision_rule': summ.get('rule'),
            'catalogue_sha256_recorded': summ.get('catalogue_sha256'), 'catalogue_sha256_now': now_sha,
            'catalogue_unchanged': bool(now_sha) and now_sha == summ.get('catalogue_sha256'),
            'seeds': seeds, 'pairs': pairs,
            'total': {'runs': tot('runs') if rec else 0, 'caught_without_rule': tot('caught_without_rule') if rec else 0,
                      'caught_with_rule': tot('caught_with_rule') if rec else 0,
                      'detection_rate_percent_without_rule': _pct(tot('caught_without_rule'), tot('runs')) if rec else None,
                      'detection_rate_percent_with_rule': _pct(tot('caught_with_rule'), tot('runs')) if rec else None,
                      'control_false_alarms_with_rule': tot('control_false_alarms_with_rule') if rec else 0},
            'limitations': limits}
