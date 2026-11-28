"""
Targeted discovery vs random testing, same execution budget (spec: universal-engine req 6).

For every regression mutant of a pair that PASSES ALL GOLDEN TESTS (the ones golden-only testing
would ship), on held-out seeds, run two searches against the real legacy program:
  targeted  the engine's schedule (random + mined boundaries + exact rounding ties + field sweep
            + structural), budget B = its own length;
  random    seeded random valid cases only, the SAME budget B.
"Detected" = the engine found a discrepancy that no declared correction covers (its stop rule);
cases_to_detect counts every case run, golden scenarios included. No minimisation (budget 0).

  python scripts\\benchmark_discovery.py --pair js-python --seeds 11 12 13
Writes evidence/benchmark-discovery-<pair>-<UTC>.json.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import statistics
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from engine.discover import discover  # noqa: E402
from engine.pairs import get_pair  # noqa: E402


def run(pair, port, seed, plan):
    d = discover(pair.run_port(port), pair, seed=seed, plan=plan, shrink_budget=0, time_limit=600)
    hit = d['stop_reason'].startswith('found')
    return {'detected': hit, 'cases': d['cases_run'], 'by_strategy': d['by_strategy'], 'golden_all_pass': d['golden_all_pass']}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--pair', default='js-python')
    ap.add_argument('--seeds', type=int, nargs='+', default=[11, 12, 13])
    a = ap.parse_args(argv)
    pair = get_pair(a.pair)
    plan = dict(pair.default_plan)
    budget = sum(1 for _ in pair.schedule(a.seeds[0], **plan))
    n_golden = sum(1 for s in pair.schedule(a.seeds[0], **plan) if s[0] == 'golden')
    rnd_plan = {k: 0 for k in plan}
    rnd_plan['n_random'] = budget - n_golden
    golden_pass = []
    for m in pair.mutants:
        if m['equivalent']:
            continue
        g = discover(pair.run_port(m['id']), pair, seed=a.seeds[0], plan={k: 0 for k in plan}, shrink_budget=0)
        if g['golden_all_pass']:
            golden_pass.append(m['id'])
    rows = []
    for port in golden_pass:
        for seed in a.seeds:
            t, r = run(pair, port, seed, plan), run(pair, port, seed, rnd_plan)
            rows.append({'port': port, 'seed': seed, 'targeted': t, 'random': r})
            print(f"{port:6} seed={seed:3}  targeted: {'FOUND' if t['detected'] else 'miss '} @{t['cases']:4}   "
                  f"random: {'FOUND' if r['detected'] else 'miss '} @{r['cases']:4}", flush=True)

    def summ(kind):
        hits = [x[kind]['cases'] for x in rows if x[kind]['detected']]
        return {'detected': len(hits), 'runs': len(rows),
                'median_cases_when_detected': statistics.median(hits) if hits else None}
    rep = {'tool': 'scripts/benchmark_discovery.py', 'observed': True, 'pair': a.pair, 'seeds': a.seeds,
           'utc': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
           'budget_cases_each': budget, 'golden_passing_regressions': golden_pass,
           'targeted': summ('targeted'), 'random': summ('random'), 'rows': rows,
           'note': 'Same case budget for both; held-out seeds; detection = an uncovered discrepancy was found.'}
    out = os.path.join(ROOT, 'evidence', f"benchmark-discovery-{a.pair}-{rep['utc'].replace(':', '').replace('-', '')}.json")
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(rep, f, indent=1)
    print(json.dumps({'targeted': rep['targeted'], 'random': rep['random']}))
    print('evidence:', os.path.relpath(out, ROOT))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
