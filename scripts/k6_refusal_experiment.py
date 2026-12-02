"""
K6: refusal-obligation experiment (protocol: docs/reviews/K6-protocol.md, written before the runs).

For every card of a pair and every seed, run the real engine (engine.challenge.run_card) and compare the Court's
ruling with the refusal obligation OFF and ON. Writes evidence/refusal-obligation-<pair>-<UTC>.json after each card.

  python scripts\\k6_refusal_experiment.py --pair cobol-python --seeds 2026 7
  python scripts\\k6_refusal_experiment.py --pair js-python --seeds 2026 7
  python scripts\\k6_refusal_experiment.py --summary          (combine the newest file of each pair; decision rule)

One heavy process at a time; stops (resumable) below --min-free-mb free memory. Standard library only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from engine import challenge as eng  # noqa: E402
from engine import court  # noqa: E402
from engine.pairs import get_pair  # noqa: E402
from fuzz.cobol_platform import free_mb  # noqa: E402

PAIRS = ('cobol-python', 'js-python')


def _atomic(path: str, obj) -> None:
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def classify(card: dict, base_verdict: str, on_release: str, off_release: str) -> str:
    """newly_caught | false_alarm | unchanged (definitions in the protocol)."""
    flipped = on_release == 'BLOCK' and off_release != 'BLOCK'
    if not flipped:
        return 'unchanged'
    if card['kind'] == 'regression' and not card.get('equivalent'):
        return 'newly_caught'
    return 'false_alarm'


def one_card(pair, refuse: set, card: dict, seed: int, time_limit: float) -> dict:
    t0 = time.time()
    out = eng.run_card(pair, 'card-x', card, seed=seed, time_limit=time_limit)
    s = out['sealed']
    off, on, breached = [], [], []
    for c in s['cases']:
        cf = c['case_file']
        off.append(court.obligation_ruling(cf, refuse, enabled=False)[0])
        r, b = court.obligation_ruling(cf, refuse, enabled=True)
        on.append(r)
        breached.append(b)
    off_rel, on_rel = court.release_ruling(off), court.release_ruling(on)
    return {'port': card['port'], 'kind': card['kind'], 'equivalent': bool(card.get('equivalent')), 'seed': seed,
            'engine_verdict': s['verdict'], 'cases': len(s['cases']), 'cases_run': s['cases_run'],
            'rulings_off': off, 'rulings_on': on, 'breached_rules': breached,
            'release_off': off_rel, 'release_on': on_rel,
            'class': classify(card, s['verdict'], on_rel, off_rel), 'seconds': round(time.time() - t0, 1)}


def summarize(rows: list[dict]) -> dict:
    t = {'newly_caught': [], 'false_alarm': [], 'unchanged': 0}
    for r in rows:
        if r['class'] == 'unchanged':
            t['unchanged'] += 1
        else:
            t[r['class']].append(f"{r['port']}@seed{r['seed']}")
    return {'cards_seeds': len(rows), 'newly_caught': t['newly_caught'], 'false_alarms': t['false_alarm'],
            'unchanged': t['unchanged']}


def run(pair_id: str, seeds: list[int], time_limit: float, min_free: int, only, resume) -> str:
    pair = get_pair(pair_id)
    led = pair.ledger()
    refuse = {r for r, e in led['by_rule'].items() if e.get('decision') == 'REFUSE_INPUT'}
    cards = [c for c in eng.card_table(pair) if not only or c['port'] in only]
    utc = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    path = resume or os.path.join(ROOT, 'evidence', f'refusal-obligation-{pair_id}-{utc}.json')
    if resume:
        with open(resume, encoding='utf-8') as f:
            doc = json.load(f)
        for s in seeds:                      # a resume may add a new seed to the same file
            if s not in doc['seeds']:
                doc['seeds'].append(s)
        doc['cards_expected'] = len(cards) * len(doc['seeds'])
        doc['complete'] = False
    else:
        doc = {'schema': 'revive.refusal-obligation/1', 'tool': 'scripts/k6_refusal_experiment.py', 'observed': True,
               'protocol': 'docs/reviews/K6-protocol.md', 'pair': pair_id, 'utc': utc, 'seeds': seeds,
               'time_limit_seconds_per_card': time_limit, 'refuse_rules': sorted(refuse),
               'refusal_obligation_flag_in_code': court.REFUSAL_OBLIGATION, 'complete': False,
               'cards_expected': len(cards) * len(seeds), 'rows': []}
    done = {(r['port'], r['seed']) for r in doc['rows']}
    for seed in seeds:
        for card in cards:
            if (card['port'], seed) in done:
                continue
            fm = free_mb()
            if fm and 0 < fm < min_free:
                doc['stopped'] = f'only {fm} MB free (< {min_free}); resume with --resume {os.path.relpath(path, ROOT)}'
                _atomic(path, doc)
                print(doc['stopped'], flush=True)
                return path
            row = one_card(pair, refuse, card, seed, time_limit)
            doc['rows'].append(row)
            doc['summary'] = summarize(doc['rows'])
            _atomic(path, doc)
            print(f"{pair_id} s{seed} {row['port']:22} {row['engine_verdict']:20} off={row['release_off']:7} "
                  f"on={row['release_on']:7} {row['class']:12} {row['seconds']}s free={free_mb()}MB", flush=True)
    doc['complete'] = len(doc['rows']) == doc['cards_expected']
    doc.pop('stopped', None)
    _atomic(path, doc)
    print(json.dumps(doc['summary']), flush=True)
    return path


def summary() -> int:
    docs, rows = {}, []
    for pid in PAIRS:
        files = sorted(glob.glob(os.path.join(ROOT, 'evidence', f'refusal-obligation-{pid}-*.json')))
        files = [f for f in files if 'summary' not in os.path.basename(f)]
        if not files:
            continue
        best = max(files, key=lambda p: (len(json.load(open(p, encoding='utf-8'))['rows']), p))
        docs[pid] = json.load(open(best, encoding='utf-8'))
        docs[pid]['_file'] = os.path.relpath(best, ROOT).replace('\\', '/')
        rows += docs[pid]['rows']
    complete = all(pid in docs and docs[pid].get('complete') for pid in PAIRS)
    s = summarize(rows)
    ho_files = sorted(glob.glob(os.path.join(ROOT, 'evidence', 'k6-holdout-summary-2*.json')))
    ho = json.load(open(ho_files[-1], encoding='utf-8')) if ho_files else None
    ho_ok = bool(ho and ho.get('complete') and ho.get('gained_by_rule') and not ho.get('control_false_alarms'))
    enable = complete and not s['false_alarms'] and ho_ok
    misses = [f"{r['port']}@seed{r['seed']}" for r in rows
              if r['kind'] == 'regression' and not r['equivalent'] and r['release_on'] != 'BLOCK']
    out = {'schema': 'revive.refusal-obligation-summary/1', 'observed': True, 'protocol': 'docs/reviews/K6-protocol.md',
           'utc': dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ'),
           'files': {pid: d['_file'] for pid, d in docs.items()}, 'complete': complete,
           'pairs': sorted(docs), 'seeds': sorted({x for d in docs.values() for x in d['seeds']}),
           'catches': s['newly_caught'], 'misses': misses, 'false_alarm_count': len(s['false_alarms']),
           'adopted': False,
           'new_mutants': ho['holdout_mutants'] if ho else [],
           'holdout': ({'summary_file': os.path.relpath(ho_files[-1], ROOT).replace('\\', '/'), 'protocol': ho['protocol'],
                        'complete': ho['complete'], 'runs': ho['holdout_runs'],
                        'caught_without_rule': len(ho['caught_without_rule']), 'caught_with_rule': len(ho['caught_with_rule']),
                        'gained_by_rule': ho['gained_by_rule'], 'control_false_alarms': ho['control_false_alarms'],
                        'decision': ho['decision']} if ho else None),
           'new_mutants_note': ('hold-out catalogue mutations/holdout.py, frozen before its run (docs/reviews/K6-holdout-protocol.md)'
                                if ho else 'hold-out experiment not run'),
           **s,
           'decision': 'ENABLE' if enable else 'KEEP_DISABLED',
           'reason': ('0 false alarms on every approved and equivalent card, a gain on the hold-out, controls clean'
                      if enable else ('experiment incomplete' if not complete else
                                      f"{len(s['false_alarms'])} false alarm(s): {', '.join(s['false_alarms'])}; "
                                      f"hold-out gain {len((ho or {}).get('gained_by_rule', []))}")),
           'flag_in_code': court.REFUSAL_OBLIGATION,
           'note': 'The flag in engine/court.py is changed by a person after reading this file; this script never edits code.'}
    path = os.path.join(ROOT, 'evidence', 'refusal-obligation-summary-' + out['utc'] + '.json')
    _atomic(path, out)
    print(json.dumps({k: out[k] for k in ('complete', 'cards_seeds', 'newly_caught', 'false_alarms', 'decision', 'reason')}, indent=1))
    print('evidence:', os.path.relpath(path, ROOT).replace('\\', '/'))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--pair', choices=PAIRS)
    ap.add_argument('--seeds', type=int, nargs='+', default=[2026, 7])
    ap.add_argument('--time-limit', type=float, default=60.0)
    ap.add_argument('--min-free-mb', type=int, default=400)
    ap.add_argument('--only', nargs='*')
    ap.add_argument('--resume')
    ap.add_argument('--summary', action='store_true')
    a = ap.parse_args(argv)
    if a.summary:
        return summary()
    if not a.pair:
        ap.error('--pair is required')
    run(a.pair, a.seeds, a.time_limit, a.min_free_mb, set(a.only or []), a.resume)
    return 0


if __name__ == '__main__':
    sys.exit(main())
