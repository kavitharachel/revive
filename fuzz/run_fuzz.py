"""
REVIVE adversarial differential fuzzer: real GnuCOBOL vs Python, same input.

  python fuzz\\run_fuzz.py --seed 2026 --count 50 --profile adversarial

Default stop rule: halt at the first FINANCIAL difference (after minimising it).
The first case of every other category is minimised and saved as well.
Evidence: evidence\\fuzz-<profile>-s<seed>-n<count>.json and
evidence\\counterexamples\\cx-*.dat (+ .json). Nothing else is written.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import platform
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)

from fuzz.compare import SEVERITY, compare_case  # noqa: E402
from fuzz.explain import explain  # noqa: E402
from fuzz.generator import NOT_APPLICABLE, make_case, strategies  # noqa: E402
from fuzz.oracle import (INVOICE_COB, INVOICE_EXE, INVOICE_PY, CobolOracle, cobc_version,  # noqa: E402
                         free_mb, load_module, sha256_file)
from fuzz.shrink import shrink  # noqa: E402

EVIDENCE = os.path.join(ROOT, 'evidence')
CX_DIR = os.path.join(EVIDENCE, 'counterexamples')


def _rel(p: str) -> str:
    return os.path.relpath(p, ROOT)


def save_counterexample(tag: str, case: dict, res: dict, shrunk: list[str], shrunk_res: dict,
                        runs: int) -> dict:
    os.makedirs(CX_DIR, exist_ok=True)
    scope = case.get('strategy') or case['profile']
    base = f'cx-{scope}-s{case["seed"]}-i{case["index"]}-{tag.lower()}'
    stem, n = base, 1
    while os.path.exists(os.path.join(CX_DIR, stem + '.dat')):  # never overwrite saved evidence
        n += 1
        stem = f'{base}-r{n}'
    dat = os.path.join(CX_DIR, stem + '.dat')
    with open(dat, 'w', encoding='ascii', newline='\n') as f:
        for r in shrunk:
            f.write(r + '\n')
    rec = {
        'category': tag, 'seed': case['seed'], 'case_index': case['index'], 'profile': case['profile'],
        'strategy_tags': case['tags'], 'original_record_count': len(case['records']),
        'shrunk_record_count': len(shrunk), 'shrink_oracle_runs': runs,
        'input_records': shrunk, 'verdict': shrunk_res['verdict'],
        'differing_fields': shrunk_res['diffs'][:20],
        'cobol_output': shrunk_res.get('cobol_lines'), 'python_output': shrunk_res.get('python_lines'),
        'cobol_error': shrunk_res.get('cobol_error'), 'python_error': shrunk_res.get('python_error'),
        'original_verdict': res['verdict'],
        'replay': f'python fuzz\\replay.py {_rel(dat)}',
        'regenerate': (f'python fuzz\\run_fuzz.py --seed {case["seed"]} --profile {case["profile"]} '
                       + (f'--strategy {case["strategy"]} ' if case.get('strategy') else '')
                       + f'--only-index {case["index"]} --no-save'),
        'dat_file': _rel(dat),
    }
    with open(os.path.join(CX_DIR, stem + '.json'), 'w', encoding='utf-8') as f:
        json.dump(rec, f, indent=2)
    return rec


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=2026)
    ap.add_argument('--count', type=int, default=50)
    ap.add_argument('--profile', choices=['valid', 'adversarial'], default='adversarial')
    ap.add_argument('--stop-on', choices=['financial', 'none'], default='financial')
    ap.add_argument('--min-free-mb', type=int, default=700)
    ap.add_argument('--memory-wait', type=int, default=120,
                    help='seconds to pause for RAM to recover before stopping')
    ap.add_argument('--only-index', type=int, default=None)
    ap.add_argument('--no-save', action='store_true')
    ap.add_argument('--strategy', default=None, help='targeted mode: use only this strategy')
    a = ap.parse_args(argv)

    module = load_module()
    indices = [a.only_index] if a.only_index is not None else list(range(a.count))
    counts = {k: 0 for k in SEVERITY}
    coverage: dict[str, dict] = {t: {'cases': 0, 'match': 0, 'differ': 0} for t in strategies(a.profile)}
    first_by_cat: dict[str, dict] = {}
    failures_index: list[dict] = []
    stop_reason, min_free, pauses = 'completed', None, []
    attribution: collections.Counter = collections.Counter()
    t0 = time.perf_counter()

    with CobolOracle() as oracle:
        executed = 0
        for idx in indices:
            if executed % 10 == 0:
                fm = free_mb()
                min_free = fm if min_free is None or (0 <= fm < min_free) else min_free
                waited = 0
                while 0 <= fm < a.min_free_mb and waited < a.memory_wait:  # pause, do not push RAM lower
                    time.sleep(5)
                    waited += 5
                    fm = free_mb()
                if waited:
                    pauses.append({'before_index': idx, 'waited_s': waited, 'free_mb_after': fm})
                if 0 <= fm < a.min_free_mb:
                    stop_reason = f'memory: {fm} MB free < {a.min_free_mb} MB after {waited}s wait'
                    break
            case = make_case(a.seed, idx, a.profile, a.strategy)
            res = compare_case(oracle, module, case['records'])
            executed += 1
            v = res['verdict']
            counts[v] += 1
            for t in set(case['tags']):
                cov = coverage.setdefault(t, {'cases': 0, 'match': 0, 'differ': 0})
                cov['cases'] += 1
                cov['match' if v == 'MATCH' else 'differ'] += 1
            if v == 'MATCH':
                continue
            rules = sorted({r['rule'] for r in explain(case['records'], res)['rules']})
            attribution['+'.join(rules) or 'UNEXPLAINED'] += 1
            failures_index.append({'index': idx, 'verdict': v, 'categories': res['categories'],
                                   'rules': rules, 'tags': case['tags']})
            if v not in first_by_cat and not a.no_save:
                if v in ('PY_CRASH', 'PY_REJECT'):
                    sig = (res['python_error'] or '').split(':')[0]

                    def failing(rs, _sig=sig, _v=v):
                        r = compare_case(oracle, module, rs)
                        return r['verdict'] == _v and (r['python_error'] or '').startswith(_sig)
                else:
                    def failing(rs, _v=v):
                        return _v in compare_case(oracle, module, rs)['categories']
                shrunk, runs = shrink(case['records'], failing)
                shrunk_res = compare_case(oracle, module, shrunk)
                first_by_cat[v] = save_counterexample(v, case, res, shrunk, shrunk_res, runs)
            if v == 'FINANCIAL' and a.stop_on == 'financial':
                stop_reason = f'stop-on-financial at case index {idx}'
                break
        oracle_runs = oracle.runs

    duration = round(time.perf_counter() - t0, 2)
    report = {
        'tool': 'REVIVE fuzz/run_fuzz.py',
        'observed': True,
        'environment': {'python': platform.python_version(), 'gnucobol': cobc_version(),
                        'platform': platform.platform()},
        'hashes_sha256': {'cobol/invoice.cob': sha256_file(INVOICE_COB),
                          'cobol/invoice.exe': sha256_file(INVOICE_EXE),
                          'python/invoice.py': sha256_file(INVOICE_PY)},
        'seed': a.seed, 'profile': a.profile, 'strategy': a.strategy, 'requested_count': len(indices),
        'executed_comparisons': executed, 'cobol_runs_total_incl_shrinking': oracle_runs,
        'verdict_counts': {k: v for k, v in counts.items() if v},
        'passed': counts['MATCH'], 'failed': executed - counts['MATCH'],
        'duration_seconds': duration, 'stop_reason': stop_reason,
        'min_free_mb_seen': min_free, 'memory_pauses': pauses, 'strategy_coverage': coverage,
        'not_applicable': NOT_APPLICABLE,
        'accounting': {
            'requested': len(indices), 'executed': executed, 'not_executed': len(indices) - executed,
            'match': counts['MATCH'], 'non_match': executed - counts['MATCH'],
            'balanced': counts['MATCH'] + sum(attribution.values()) == executed,
            'non_match_by_rule': dict(attribution.most_common()),
            'unexplained': attribution.get('UNEXPLAINED', 0),
            'genuine_python_crashes': counts['PY_CRASH'],
            'intended_python_rejections': counts['PY_REJECT'],
        },
        'failing_cases': failures_index,  # every non-MATCH case (no cap)
        'first_counterexample_by_category': first_by_cat,
        'limitations': ['Bounded, seeded sample: agreement on these cases is not proof of '
                        'equivalence on all inputs.',
                        'Only CR/LF line terminators are stripped before comparison.'],
        'reproduce': (f'python fuzz\\run_fuzz.py --seed {a.seed} --count {a.count} --profile {a.profile}'
                      + (f' --strategy {a.strategy}' if a.strategy else '') + f' --stop-on {a.stop_on}'),
    }
    if not a.no_save:
        os.makedirs(EVIDENCE, exist_ok=True)
        scope = f'{a.profile}-{a.strategy}' if a.strategy else a.profile
        base = os.path.join(EVIDENCE, f'fuzz-{scope}-s{a.seed}-n{a.count}-stop-{a.stop_on}')
        out, n = base + '.json', 1
        while os.path.exists(out):  # never overwrite an earlier run's evidence
            n += 1
            out = f'{base}-r{n}.json'
        with open(out, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2)
        report['evidence_file'] = _rel(out)
    print(json.dumps({k: report[k] for k in ('seed', 'profile', 'executed_comparisons', 'passed', 'failed',
                                             'verdict_counts', 'duration_seconds', 'stop_reason',
                                             'min_free_mb_seen', 'accounting')}, indent=1))
    for cat, cx in first_by_cat.items():
        print(f'[{cat}] case {cx["case_index"]}: {cx["original_record_count"]} -> '
              f'{cx["shrunk_record_count"]} records  replay: {cx["replay"]}')
    return 0 if counts['MATCH'] == executed else 1


if __name__ == '__main__':
    from fuzz.console import utf8_console
    utf8_console()
    sys.exit(main())
