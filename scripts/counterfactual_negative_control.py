"""
Negative control for Counterfactual Replay: seeded port bugs must NOT be explained away.

  python scripts\\counterfactual_negative_control.py --count 300

Runs the real COBOL binary once per seeded adversarial case, then, for every
catalogue mutant (mutations/catalog.py), runs the mutant port in the isolated
worker and the full forensic verdict. Reports per mutant:
  * port_defect_cases  - cases judged PORT_DEFECT (the bug is caught);
  * hidden_by_input_rules - of those, cases where the old input-shape explainer
    (fuzz/explain.py) would have called the difference "explained" because a
    register rule appears in the input (defect B3). Counterfactual replay
    refuses to explain these away.
Writes evidence/counterfactual-negative-control-s<seed>-n<count>[-rN].json.
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from fuzz.casefile import forensic_verdict, post_run_rules  # noqa: E402
from fuzz.compare import classify  # noqa: E402
from fuzz.counterfactual import replay_cases  # noqa: E402
from fuzz.explain import analyze  # noqa: E402
from fuzz.generator import make_case  # noqa: E402
from fuzz.oracle import INVOICE_PY, CobolOracle, free_mb, sha256_file  # noqa: E402
from fuzz.shadow_worker import run_variants  # noqa: E402
from mutations.catalog import MUTANTS  # noqa: E402

EV = os.path.join(ROOT, 'evidence')


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=2026)
    ap.add_argument('--count', type=int, default=300)
    ap.add_argument('--profile', default='adversarial', choices=['valid', 'adversarial'])
    ap.add_argument('--min-free-mb', type=int, default=700)
    a = ap.parse_args(argv)
    t0 = time.time()
    cases = [make_case(a.seed, i, a.profile) for i in range(a.count)]
    with CobolOracle() as o:
        cobol = [o.run(c['records']) for c in cases]
    rules0 = [[h['rule'] for h in analyze(c['records'])] for c in cases]
    out, stop = [], 'completed'
    for m in MUTANTS:
        free = free_mb()
        if free < a.min_free_mb:
            time.sleep(10)
            if free_mb() < a.min_free_mb:
                stop = f'memory below {a.min_free_mb} MB before {m["id"]}'
                break
        port = run_variants([{'id': i, 'switches': [], 'records': c['records']} for i, c in enumerate(cases)],
                            port=m['id'], timeout=300)
        if port.get('worker_error'):
            out.append({'id': m['id'], 'name': m['name'], 'error': port['worker_error']})
            continue
        todo = []
        for i, c in enumerate(cases):
            pr = port['results'][i]
            cmp = classify(cobol[i], pr)
            if cmp['verdict'] != 'MATCH':
                todo.append((i, pr, cmp))
        verdicts = collections.Counter({'FAITHFUL': len(cases) - len(todo)})
        hidden, examples = 0, []
        if todo:
            ps = replay_cases([{'records': cases[i]['records'], 'cobol': cobol[i], 'rules': rules0[i]}
                               for i, _, _ in todo], port=m['id'], timeout=300)
            for (i, pr, cmp), p in zip(todo, ps):
                full = [h['rule'] for h in post_run_rules(cases[i]['records'], pr.get('lines'), cobol[i])]
                v, _ = forensic_verdict(cmp['verdict'], pr.get('error'), p, full)
                verdicts[v] += 1
                if v == 'PORT_DEFECT':
                    if full:
                        hidden += 1
                    if len(examples) < 3:
                        examples.append({'index': i, 'comparison': cmp['verdict'], 'input_rules': full})
        out.append({'id': m['id'], 'name': m['name'], 'expected_equivalent': bool(m.get('equivalent')),
                    'verdicts': dict(verdicts), 'port_defect_cases': verdicts.get('PORT_DEFECT', 0),
                    'hidden_by_input_rules': hidden, 'caught': verdicts.get('PORT_DEFECT', 0) > 0,
                    'examples': examples})
        print(f"{m['id']:4} defects={verdicts.get('PORT_DEFECT', 0):4} hidden_by_rules={hidden:4} "
              + ' '.join(f'{k}={n}' for k, n in sorted(verdicts.items())), flush=True)
    utc = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    rep = {'tool': 'scripts/counterfactual_negative_control.py', 'observed': True, 'utc': utc,
           'seed': a.seed, 'profile': a.profile, 'count': a.count, 'stop_reason': stop,
           'duration_seconds': round(time.time() - t0, 1),
           'hashes_sha256': {'python/invoice.py': sha256_file(INVOICE_PY),
                             'fuzz/legacy_switches.py': sha256_file(os.path.join(ROOT, 'fuzz', 'legacy_switches.py'))},
           'summary': {'mutants': len(out), 'caught': sum(1 for r in out if r.get('caught')),
                       'not_caught': [r['id'] for r in out if not r.get('caught')],
                       'hidden_by_input_rules_total': sum(r.get('hidden_by_input_rules', 0) for r in out)},
           'mutants': out,
           'reproduce': f'python scripts\\counterfactual_negative_control.py --count {a.count} --seed {a.seed}'}
    base = os.path.join(EV, f'counterfactual-negative-control-s{a.seed}-n{a.count}')
    p, n = base + '.json', 2
    while os.path.exists(p):
        p, n = f'{base}-r{n}.json', n + 1
    with open(p, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(rep, f, indent=2)
    print(json.dumps(rep['summary'], indent=1))
    print('evidence:', os.path.relpath(p, ROOT))
    return 0 if stop == 'completed' else 3


if __name__ == '__main__':
    from fuzz.console import utf8_console
    utf8_console()
    sys.exit(main())
