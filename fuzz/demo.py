"""
Signature demonstration (Séance Trace 2.0). Every number comes from a real run.

  1. A deliberately flawed Python translation (mutant M8: the overflow guard
     `>` written as `>=`) passes all four golden tests.
  2. REVIVE runs seeded verification against the real COBOL binary.
  3. A financial discrepancy is found.
  4. The failing input is minimised (oracle-checked at every step).
  5. The exact differing fields are reported.
  6. The corrected implementation (python/invoice.py) is checked on the same
     golden files, the same seeded cases and the minimised counterexample.

    python fuzz\\demo.py            # prints a summary, saves evidence JSON
    python fuzz\\demo.py --no-save

Bounded: at most --max-cases seeded cases and --shrink-budget oracle runs.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from fuzz.compare import classify  # noqa: E402
from fuzz.explain import explain  # noqa: E402
from fuzz.generator import make_case  # noqa: E402
from fuzz.oracle import (INVOICE_COB, INVOICE_EXE, INVOICE_PY, CobolOracle, cobc_version,  # noqa: E402
                         free_mb, load_module, read_source, run_python, sha256_file)
from fuzz.shrink import shrink  # noqa: E402
from mutations.catalog import MUTANTS, apply  # noqa: E402

SCENARIOS = ['basic', 'edge', 'invalid', 'rounding']
FLAW_ID = 'M8'


def _lines(path):
    with open(path, encoding='ascii') as f:
        return [ln.rstrip('\r\n') for ln in f]


def _golden():
    return {s: (_lines(os.path.join(ROOT, 'cobol', 'testdata', f'input_{s}.dat')),
                _lines(os.path.join(ROOT, 'golden', f'output_{s}.txt'))) for s in SCENARIOS}


def run_demo(seed: int = 2026, max_cases: int = 40, shrink_budget: int = 30,
             min_free_mb: int = 600) -> dict:
    t0 = time.perf_counter()
    flaw = next(m for m in MUTANTS if m['id'] == FLAW_ID)
    src, why = apply(read_source(), flaw)
    if src is None:
        return {'ok': False, 'error': f'flaw could not be applied: {why}'}
    flawed = load_module(src, 'demo_flawed')
    fixed = load_module(None, 'demo_corrected')
    golden = _golden()
    steps = []

    # 1. golden tests
    g_flawed = {s: run_python(flawed, inp)['lines'] == gold for s, (inp, gold) in golden.items()}
    steps.append({'step': 1, 'name': 'Flawed translation vs golden files',
                  'flaw': {'id': flaw['id'], 'name': flaw['name'],
                           'patch': [{'old': o.strip(), 'new': n.strip()} for o, n in flaw['patches']]},
                  'golden_pass': g_flawed, 'passed_all': all(g_flawed.values())})

    found, tried, agree_cases = None, [], []
    with CobolOracle() as oracle:
        # 2-3. seeded verification against real COBOL
        for idx in range(max_cases):
            if 0 <= free_mb() < min_free_mb:
                steps.append({'step': 2, 'name': 'stopped', 'reason': f'free memory below {min_free_mb} MB'})
                break
            case = make_case(seed, idx, 'valid')
            c = oracle.run(case['records'])
            o = run_python(fixed, case['records'])
            f = run_python(flawed, case['records'])
            agrees = c['error'] is None and o['lines'] == c['lines']
            tried.append({'index': idx, 'original_agrees_with_cobol': agrees, 'tags': case['tags']})
            if agrees:
                agree_cases.append(case['records'])
                if f['lines'] != c['lines']:
                    found = case
                    break
        steps.append({'step': 2, 'name': 'Seeded verification against real GnuCOBOL',
                      'profile': 'valid', 'seed': seed, 'cases_run': len(tried),
                      'cobol_runs': oracle.runs})
        if found is None:
            steps.append({'step': 3, 'name': 'Discrepancy search', 'found': False})
            return _finish(steps, t0, seed, False, oracle.runs)
        c = oracle.run(found['records'])
        res = classify(c, run_python(flawed, found['records']))
        steps.append({'step': 3, 'name': 'Discrepancy found', 'found': True,
                      'case': f'valid seed {seed} index {found["index"]}',
                      'records': len(found['records']), 'verdict': res['verdict']})

        # 4. minimise (predicate keeps the input oracle-agreeing for the original)
        def failing(rs):
            co = oracle.run(rs)
            if co['error'] or run_python(fixed, rs)['lines'] != co['lines']:
                return False
            return run_python(flawed, rs)['lines'] != co['lines']

        shrunk, runs = shrink(found['records'], failing, shrink_budget)
        steps.append({'step': 4, 'name': 'Counterexample minimised',
                      'from_records': len(found['records']), 'to_records': len(shrunk),
                      'oracle_runs': runs, 'records': shrunk})

        # 5. precise difference
        co = oracle.run(shrunk)
        fl = run_python(flawed, shrunk)
        res = classify(co, fl)
        res['python_lines'] = fl['lines']
        fin = [d for d in res['diffs'] if d['category'] in ('FINANCIAL', 'STRUCTURE', 'STATUS')]
        steps.append({'step': 5, 'name': 'Precise discrepancy', 'verdict': res['verdict'],
                      'categories': res['categories'], 'diffs': fin[:12],
                      'cobol_output': co['lines'], 'flawed_output': fl['lines'],
                      'source_attribution': {
                          'cobol': 'invoice.cob:253 `IF WS-INV-SUBTOTAL > 999999.99`',
                          'python_flaw': 'overflow guard written as `>=` (mutant M8)'},
                      'register_rules_triggered': [r['rule'] for r in explain(shrunk)['rules']]})

        # 6. corrected implementation, same checks
        g_fixed = {s: run_python(fixed, inp)['lines'] == gold for s, (inp, gold) in golden.items()}
        cx_ok = run_python(fixed, shrunk)['lines'] == co['lines']
        same_cases_ok = all(run_python(fixed, rs)['lines'] == oracle.run(rs)['lines'] for rs in agree_cases)
        steps.append({'step': 6, 'name': 'Corrected implementation re-verified',
                      'golden_pass': g_fixed, 'counterexample_matches_cobol': cx_ok,
                      'agreeing_seeded_cases_rechecked': len(agree_cases),
                      'all_rechecked_match': same_cases_ok,
                      'passed_all': all(g_fixed.values()) and cx_ok and same_cases_ok})
        return _finish(steps, t0, seed, True, oracle.runs)


def _finish(steps, t0, seed, found, cobol_runs):
    return {
        'ok': True, 'mode': 'LIVE LOCAL EXECUTION', 'observed': True, 'found': found,
        'seed': seed, 'steps': steps, 'cobol_runs': cobol_runs,
        'duration_seconds': round(time.perf_counter() - t0, 2),
        'environment': {'cobc': cobc_version(), 'python': sys.version.split()[0]},
        'hashes': {'invoice.cob': sha256_file(INVOICE_COB), 'invoice.exe': sha256_file(INVOICE_EXE),
                   'invoice.py': sha256_file(INVOICE_PY)},
        'reproduce': f'python fuzz\\demo.py --seed {seed}',
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=2026)
    ap.add_argument('--max-cases', type=int, default=40)
    ap.add_argument('--shrink-budget', type=int, default=30)
    ap.add_argument('--no-save', action='store_true')
    a = ap.parse_args(argv)
    rep = run_demo(a.seed, a.max_cases, a.shrink_budget)
    for s in rep.get('steps', []):
        brief = {k: v for k, v in s.items() if k not in ('cobol_output', 'flawed_output', 'diffs', 'records')}
        print(json.dumps(brief))
    if not a.no_save and rep.get('ok'):
        os.makedirs(os.path.join(ROOT, 'evidence'), exist_ok=True)
        base, n = os.path.join(ROOT, 'evidence', f'demo-signature-s{a.seed}'), 1
        out = base + '.json'
        while os.path.exists(out):
            n += 1
            out = f'{base}-r{n}.json'
        with open(out, 'w', encoding='utf-8') as f:
            json.dump(rep, f, indent=2)
        print('evidence:', os.path.relpath(out, ROOT))
    return 0 if rep.get('ok') and rep.get('found') else 1


if __name__ == '__main__':
    from fuzz.console import utf8_console
    utf8_console()
    sys.exit(main())
