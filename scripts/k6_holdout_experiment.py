"""
K6 hold-out experiment (protocol: docs/reviews/K6-holdout-protocol.md, frozen and committed BEFORE the first run).

For each hold-out mutant (mutations/holdout.py) and each control (the shipped port), run the real discovery and the
forensic judge on the mutated source, then compare the Court's ruling with the refusal obligation OFF and ON.
Nothing is written into the repository except the evidence files below. The refusal rule in engine/court.py is never edited.

  python scripts\\k6_holdout_experiment.py --pair cobol-python
  python scripts\\k6_holdout_experiment.py --pair js-python
  python scripts\\k6_holdout_experiment.py --summary

Writes evidence/k6-holdout-<pair>-<UTC>.json after each mutant, and evidence/k6-holdout-summary-<UTC>.json.
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import hashlib
import json
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from engine import court  # noqa: E402
from engine import source_runner as sr  # noqa: E402
from engine.discover import discover  # noqa: E402
from engine.pairs import get_pair  # noqa: E402
from fuzz.cobol_platform import free_mb  # noqa: E402
from mutations import holdout  # noqa: E402

PAIRS = ('cobol-python', 'js-python')
CATALOGUE = {'cobol-python': 'HOLDOUT', 'js-python': 'HOLDOUT_JS'}
SEVERITY = {'FAITHFUL': 0, 'APPROVED_DIVERGENCE': 1, 'UNRESOLVED': 2, 'PORT_DEFECT': 3}


def _atomic(path: str, obj) -> None:
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def catalogue_sha256() -> str:
    with open(os.path.join(ROOT, 'mutations', 'holdout.py'), 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def run_source(pair, source: str, refuse: set, seed: int, time_limit: float) -> dict:
    t0 = time.time()
    try:
        mod = sr.load(source)
    except Exception as e:  # noqa: BLE001 - recorded, never hidden
        return {'status': 'INVALID', 'error': f'{type(e).__name__}: {e}'[:300]}
    disc = discover(lambda records: sr.run(mod, records), pair, seed=seed, time_limit=time_limit, plan=pair.default_plan)
    cases = []
    with pair.oracle() as oracle:
        vr = sr.variants_runner(pair, source)
        for d in disc['forwarded']:
            legacy = oracle.run(d['minimal'])
            j = sr.judge(pair, source, d['minimal'], legacy, vr)
            cf = {'verdict': j['verdict'], 'detected_rules': [{'rule': r} for r in j['detected_rules']],
                  'python': {'error': j['port_error']}}
            off = court.obligation_ruling(cf, refuse, enabled=False)[0]
            on, breached = court.obligation_ruling(cf, refuse, enabled=True)
            cases.append({'strategy': d['strategy'], 'engine_verdict': j['verdict'], 'ruling_off': off, 'ruling_on': on,
                          'breached_rules': breached, 'detected_rules': j['detected_rules'],
                          'minimal_records': d['minimal']})
    off_rel = court.release_ruling([c['ruling_off'] for c in cases]) if cases else 'CLEAR'
    on_rel = court.release_ruling([c['ruling_on'] for c in cases]) if cases else 'CLEAR'
    return {'status': 'RUN', 'golden_all_pass': disc['golden_all_pass'], 'cases_run': disc['cases_run'],
            'discrepancies_found': disc['discrepancies_found'], 'stop_reason': disc['stop_reason'], 'cases': cases,
            'release_off': off_rel, 'release_on': on_rel, 'caught_off': off_rel == 'BLOCK', 'caught_on': on_rel == 'BLOCK',
            'seconds': round(time.time() - t0, 1)}


def run(pair_id: str, seeds, time_limit: float, min_free: int, resume) -> str:
    pair = get_pair(pair_id)
    refuse = {r for r, e in pair.ledger()['by_rule'].items() if e.get('decision') == 'REFUSE_INPUT'}
    canonical = pair.port_source('canonical')
    items = [('control', {'id': 'canonical', 'name': 'the shipped port (control)'}, canonical)]
    for m in getattr(holdout, CATALOGUE[pair_id]):
        src, err = holdout.apply(canonical, m)
        items.append(('holdout', m, src if src is not None else None))
        if src is None:
            items[-1] = ('invalid', {**m, 'reason': err}, None)
    utc = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    path = resume or os.path.join(ROOT, 'evidence', f'k6-holdout-{pair_id}-{utc}.json')
    if resume:
        doc = json.load(open(resume, encoding='utf-8'))
    else:
        doc = {'schema': 'revive.k6-holdout/1', 'tool': 'scripts/k6_holdout_experiment.py', 'observed': True,
               'protocol': 'docs/reviews/K6-holdout-protocol.md', 'catalogue_sha256': catalogue_sha256(), 'pair': pair_id,
               'utc': utc, 'seeds': list(seeds), 'time_limit_seconds': time_limit, 'refuse_rules': sorted(refuse),
               'refusal_obligation_flag_in_code': court.REFUSAL_OBLIGATION, 'complete': False,
               'expected_rows': len(items) * len(seeds), 'rows': []}
    done = {(r['id'], r['seed']) for r in doc['rows']}
    for seed in seeds:
        for kind, m, src in items:
            if (m['id'], seed) in done:
                continue
            fm = free_mb()
            if fm and 0 < fm < min_free:
                doc['stopped'] = f'only {fm} MB free (< {min_free}); resume with --resume'
                _atomic(path, doc)
                print(doc['stopped'], flush=True)
                return path
            row = {'id': m['id'], 'kind': kind, 'name': m.get('name'), 'family': m.get('family'), 'seed': seed}
            if kind == 'invalid':
                row.update(status='INVALID', error=m.get('reason'))
            else:
                row.update(run_source(pair, src, refuse, seed, time_limit))
            doc['rows'].append(row)
            _atomic(path, doc)
            print(f"{pair_id} s{seed} {m['id']:10} {row['status']:8} off={row.get('release_off')} on={row.get('release_on')} "
                  f"golden_pass={row.get('golden_all_pass')} {row.get('seconds')}s free={free_mb()}MB", flush=True)
    doc['complete'] = len(doc['rows']) == doc['expected_rows']
    doc.pop('stopped', None)
    _atomic(path, doc)
    return path


def _newest(pattern: str):
    files = sorted(glob.glob(os.path.join(ROOT, 'evidence', pattern)))
    return max(files, key=lambda p: (len(json.load(open(p, encoding='utf-8')).get('rows', [])), p)) if files else None


def summary() -> int:
    docs, rows = {}, []
    for pid in PAIRS:
        p = _newest(f'k6-holdout-{pid}-2*.json')
        if p:
            docs[pid] = json.load(open(p, encoding='utf-8'))
            docs[pid]['_file'] = os.path.relpath(p, ROOT).replace('\\', '/')
            rows += [{**r, 'pair': pid} for r in docs[pid]['rows']]
    complete = all(pid in docs and docs[pid].get('complete') for pid in PAIRS)
    hold = [r for r in rows if r['kind'] == 'holdout' and r['status'] == 'RUN']
    ctrl = [r for r in rows if r['kind'] == 'control' and r['status'] == 'RUN']
    key = lambda r: f"{r['id']}@seed{r['seed']}"  # noqa: E731
    caught_off = [key(r) for r in hold if r['caught_off']]
    caught_on = [key(r) for r in hold if r['caught_on']]
    gained = [key(r) for r in hold if r['caught_on'] and not r['caught_off']]
    lost = [key(r) for r in hold if r['caught_off'] and not r['caught_on']]
    golden_would_ship = [key(r) for r in hold if r.get('golden_all_pass')]
    ctrl_alarms = [key(r) for r in ctrl if r['release_on'] == 'BLOCK']
    k6 = _newest('refusal-obligation-summary-2*.json')
    prev_alarms = json.load(open(k6, encoding='utf-8')).get('false_alarms', []) if k6 else None
    enable = complete and bool(gained) and not ctrl_alarms and prev_alarms == []
    out = {'schema': 'revive.k6-holdout-summary/1', 'observed': True, 'protocol': 'docs/reviews/K6-holdout-protocol.md',
           'utc': dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ'), 'complete': complete,
           'catalogue_sha256': catalogue_sha256(), 'files': {p: d['_file'] for p, d in docs.items()},
           'seeds': sorted({r['seed'] for r in rows}), 'holdout_mutants': sorted({r['id'] for r in hold}),
           'holdout_runs': len(hold), 'invalid': [key(r) for r in rows if r['status'] == 'INVALID'],
           'caught_without_rule': caught_off, 'caught_with_rule': caught_on, 'gained_by_rule': gained,
           'lost_by_rule': lost, 'golden_tests_would_ship': golden_would_ship,
           'control_false_alarms': ctrl_alarms, 'earlier_k6_false_alarms': prev_alarms,
           'earlier_k6_summary': os.path.relpath(k6, ROOT).replace('\\', '/') if k6 else None,
           'decision': 'ENABLE' if enable else 'KEEP_DISABLED',
           'reason': ('experiment incomplete' if not complete else
                      f"gain on hold-out {len(gained)}, hold-out control false alarms {len(ctrl_alarms)}, "
                      f"earlier K6 false alarms {len(prev_alarms or [])}"),
           'rule': 'ENABLE only if the run is complete, the rule gains at least one hold-out catch, and there are '
                   'zero false alarms in the hold-out controls AND in the earlier K6 summary.',
           'note': 'This script never edits engine/court.py; a person changes the flag after reading this file.'}
    path = os.path.join(ROOT, 'evidence', 'k6-holdout-summary-' + out['utc'] + '.json')
    _atomic(path, out)
    print(json.dumps({k: out[k] for k in ('complete', 'holdout_runs', 'caught_without_rule', 'caught_with_rule',
                                          'gained_by_rule', 'control_false_alarms', 'earlier_k6_false_alarms',
                                          'decision', 'reason')}, indent=1))
    print('evidence:', os.path.relpath(path, ROOT).replace('\\', '/'))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--pair', choices=PAIRS)
    ap.add_argument('--seeds', type=int, nargs='+', default=[2026, 7, 11])
    ap.add_argument('--time-limit', type=float, default=60.0)
    ap.add_argument('--min-free-mb', type=int, default=400)
    ap.add_argument('--resume')
    ap.add_argument('--summary', action='store_true')
    a = ap.parse_args(argv)
    if a.summary:
        return summary()
    if not a.pair:
        ap.error('--pair is required')
    run(a.pair, a.seeds, a.time_limit, a.min_free_mb, a.resume)
    return 0


if __name__ == '__main__':
    sys.exit(main())
