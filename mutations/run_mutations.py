"""
Run every mutant against (a) the frozen golden scenarios and (b) a fuzz corpus
restricted to cases where the ORIGINAL Python output equals the real COBOL
output. Cases with a known real COBOL/Python discrepancy are excluded, so a
mutant can never be "killed" by a pre-existing divergence.

  python mutations\\run_mutations.py --seed 2026 --valid 300 --adversarial 300

Score = KILLED / (KILLED + SURVIVED). EQUIVALENT and INVALID are reported
separately and excluded from the denominator.

Kill sources (reported separately, see report['mutation_score']):
  golden   frozen golden files (real COBOL output)
  fuzz     full-output COBOL oracle on agreeing cases
  footer   COBOL oracle restricted to the report footer (GRAND TOTAL line,
           error count) on cases excluded ONLY because of known body
           differences (e.g. D5) while the original's footer equals COBOL's
  contract Python-only rules where the port deliberately differs from COBOL
           (mutations/contracts.py). Not an oracle; scored separately.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)

from fuzz.compare import diff_outputs  # noqa: E402
from fuzz.generator import make_case  # noqa: E402
from fuzz.oracle import (INVOICE_PY, CobolOracle, free_mb, load_module, read_source,  # noqa: E402
                         run_python, sha256_file)
from fuzz.shrink import shrink  # noqa: E402
from mutations.catalog import MUTANTS, apply  # noqa: E402
from mutations.contracts import run_contracts  # noqa: E402

FOOTER_LINES = 3  # GRAND TOTAL, Errors/warnings, closing separator

SCENARIOS = ['basic', 'edge', 'invalid', 'rounding']
EVIDENCE = os.path.join(ROOT, 'evidence')
CX_DIR = os.path.join(EVIDENCE, 'counterexamples')


def _memory_ok(min_mb: int, wait_s: int) -> bool:
    """True when free RAM >= min_mb. Waits up to wait_s (polling) before giving up."""
    deadline = time.monotonic() + wait_s
    while True:
        f = free_mb()
        if f < 0 or f >= min_mb:
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(5)


def _lines(path: str) -> list[str]:
    with open(path, encoding='ascii') as f:
        return [ln.rstrip('\r\n') for ln in f]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=2026)
    ap.add_argument('--valid', type=int, default=300)
    ap.add_argument('--adversarial', type=int, default=300)
    ap.add_argument('--min-free-mb', type=int, default=700)
    ap.add_argument('--shrink-budget', type=int, default=40)
    ap.add_argument('--no-save', action='store_true')
    ap.add_argument('--tag', default='', help='suffix for the evidence file name, e.g. phaseA')
    ap.add_argument('--memory-wait', type=int, default=120,
                    help='seconds to pause for RAM to recover before marking work UNEXECUTED')
    a = ap.parse_args(argv)
    t0 = time.perf_counter()

    source = read_source()
    original = load_module(source, 'invoice_original')
    golden = {s: (_lines(os.path.join(ROOT, 'cobol', 'testdata', f'input_{s}.dat')),
                  _lines(os.path.join(ROOT, 'golden', f'output_{s}.txt'))) for s in SCENARIOS}
    for s, (inp, gold) in golden.items():  # baseline sanity: original must reproduce golden
        if run_python(original, inp)['lines'] != gold:
            print(f'ABORT: original invoice.py does not reproduce golden/{s}')
            return 2

    if run_contracts(original):
        print('ABORT: original invoice.py fails its own contract checks:', run_contracts(original))
        return 2

    corpus, footer_corpus, excluded, stop_reason = [], [], {'valid': 0, 'adversarial': 0}, 'completed'
    with CobolOracle() as oracle:
        for profile, n in (('valid', a.valid), ('adversarial', a.adversarial)):
            for idx in range(n):
                if idx % 10 == 0 and not _memory_ok(a.min_free_mb, a.memory_wait):
                    stop_reason = f'memory below {a.min_free_mb} MB while building corpus'
                    break
                case = make_case(a.seed, idx, profile)
                c = oracle.run(case['records'])
                p = run_python(original, case['records'])
                if c['error'] is None and p['error'] is None and c['lines'] == p['lines']:
                    corpus.append({'profile': profile, 'index': idx, 'records': case['records'],
                                   'cobol': c['lines']})
                else:
                    excluded[profile] += 1
                    if (c['error'] is None and p['error'] is None
                            and c['lines'][-FOOTER_LINES:] == p['lines'][-FOOTER_LINES:]):
                        footer_corpus.append({'profile': profile, 'index': idx,
                                              'records': case['records'],
                                              'footer': c['lines'][-FOOTER_LINES:]})
            if stop_reason != 'completed':
                break

        results = []
        for m in MUTANTS:
            if not _memory_ok(a.min_free_mb, a.memory_wait):
                stop_reason = f'memory below {a.min_free_mb} MB during mutant {m["id"]}'
                results.append({'id': m['id'], 'name': m['name'], 'status': 'UNEXECUTED',
                                'reason': stop_reason})
                continue
            src, why = apply(source, m)
            r = {'id': m['id'], 'family': m['family'], 'name': m['name'],
                 'patches': [{'old': o, 'new': n} for o, n in m['patches']],
                 'expected_equivalent': m.get('equivalent')}
            if src is None:
                r.update(status='INVALID', reason=why)
                results.append(r)
                continue
            try:
                mod = load_module(src, f'mutant_{m["id"]}')
            except Exception as e:
                r.update(status='INVALID', reason=f'compile/load error: {e}')
                results.append(r)
                continue
            killed_golden = []
            for s, (inp, gold) in golden.items():
                out = run_python(mod, inp)
                if out['lines'] != gold:
                    killed_golden.append(s)
            fuzz_kills, first = 0, None
            for case in corpus:
                out = run_python(mod, case['records'])
                if out['lines'] != case['cobol']:
                    fuzz_kills += 1
                    if first is None:
                        first = (case, out)
            footer_kills = 0
            for case in footer_corpus:
                out = run_python(mod, case['records'])
                if out['lines'] is None or out['lines'][-FOOTER_LINES:] != case['footer']:
                    footer_kills += 1
            contract_fail = run_contracts(mod)
            r['killed_by_golden'] = killed_golden
            r['fuzz_cases_killing'] = fuzz_kills
            r['fuzz_cases_total'] = len(corpus)
            r['footer_cases_killing'] = footer_kills
            r['footer_cases_total'] = len(footer_corpus)
            r['contracts_failed'] = contract_fail
            oracle_kill = bool(killed_golden or fuzz_kills or footer_kills)
            r['killed_by_oracle'] = oracle_kill
            if oracle_kill or contract_fail:
                r['status'] = 'KILLED'
                if m.get('equivalent'):
                    r['note'] = 'equivalence claim refuted by execution'
                if first is not None and not a.no_save:
                    case, out = first

                    def failing(rs, _mod=mod):
                        c = oracle.run(rs)
                        if c['error'] or run_python(original, rs)['lines'] != c['lines']:
                            return False  # must stay on oracle-agreeing input
                        return run_python(_mod, rs)['lines'] != c['lines']

                    shrunk, runs = shrink(case['records'], failing, a.shrink_budget)
                    c = oracle.run(shrunk)
                    mo = run_python(mod, shrunk)
                    if c['lines'] is not None and mo['lines'] is not None:
                        diffs = diff_outputs(c['lines'], mo['lines'])[:8]
                    else:
                        diffs = mo['error'] or c['error']
                    os.makedirs(CX_DIR, exist_ok=True)
                    stem, k = f'mut-{m["id"]}-s{a.seed}', 1
                    while os.path.exists(os.path.join(CX_DIR, stem + '.dat')):
                        k += 1
                        stem = f'mut-{m["id"]}-s{a.seed}-r{k}'
                    dat = os.path.join(CX_DIR, stem + '.dat')
                    with open(dat, 'w', encoding='ascii', newline='\n') as f:
                        f.write('\n'.join(shrunk) + '\n')
                    r['counterexample'] = {
                        'source_case': f'{case["profile"]} seed {a.seed} index {case["index"]}',
                        'original_records': len(case['records']), 'shrunk_records': len(shrunk),
                        'shrink_oracle_runs': runs, 'input_records': shrunk,
                        'diffs_mutant_vs_cobol': diffs, 'file': os.path.relpath(dat, ROOT)}
            else:
                r['status'] = 'EQUIVALENT' if m.get('equivalent') else 'SURVIVED'
            results.append(r)
        cobol_runs = oracle.runs

    killed = sum(r['status'] == 'KILLED' for r in results)
    survived = sum(r['status'] == 'SURVIVED' for r in results)
    denom = killed + survived
    oracle_killed = sum(r['status'] == 'KILLED' and r.get('killed_by_oracle') for r in results)
    report = {
        'tool': 'REVIVE mutations/run_mutations.py', 'observed': True, 'seed': a.seed,
        'invoice_py_sha256': sha256_file(INVOICE_PY),
        'corpus': {'agreeing_cases': len(corpus), 'excluded_known_divergence': excluded,
                   'footer_agreeing_cases': len(footer_corpus),
                   'requested': {'valid': a.valid, 'adversarial': a.adversarial}},
        'cobol_runs': cobol_runs, 'stop_reason': stop_reason,
        'counts': {s: sum(r['status'] == s for r in results)
                   for s in ('KILLED', 'SURVIVED', 'EQUIVALENT', 'INVALID', 'UNEXECUTED')},
        'mutation_score': {'killed': killed, 'non_equivalent_valid': denom,
                           'percent': round(100.0 * killed / denom, 1) if denom else None,
                           'formula': 'killed / (killed + survived) x 100',
                           'oracle_only': {
                               'killed': oracle_killed, 'non_equivalent_valid': denom,
                               'percent': round(100.0 * oracle_killed / denom, 1) if denom else None,
                               'note': 'kills by golden, fuzz or footer COBOL oracle only; '
                                       'contract-only kills excluded'}},
        'duration_seconds': round(time.perf_counter() - t0, 2),
        'mutants': results,
        'reproduce': f'python mutations\\run_mutations.py --seed {a.seed} --valid {a.valid} '
                     f'--adversarial {a.adversarial}',
    }
    if not a.no_save:
        os.makedirs(EVIDENCE, exist_ok=True)
        tag = f'-{a.tag}' if a.tag else ''
        base = os.path.join(EVIDENCE, f'mutations-s{a.seed}-v{a.valid}-a{a.adversarial}{tag}')
        out, n = base + '.json', 1
        while os.path.exists(out):
            n += 1
            out = f'{base}-r{n}.json'
        with open(out, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2)
        report['evidence_file'] = os.path.relpath(out, ROOT)
    for r in results:
        print(f'{r["id"]:<4} {r["status"]:<10} golden={",".join(r.get("killed_by_golden", [])) or "-":<24} '
              f'fuzz={r.get("fuzz_cases_killing", "-")}/{r.get("fuzz_cases_total", "-")}  '
              f'footer={r.get("footer_cases_killing", "-")}/{r.get("footer_cases_total", "-")}  '
              f'contract={len(r.get("contracts_failed", []))}  {r["name"]}')
    print(json.dumps({k: report[k] for k in ('corpus', 'counts', 'mutation_score', 'duration_seconds',
                                             'stop_reason')}, indent=1))
    print('evidence:', report.get('evidence_file'))
    return 0


if __name__ == '__main__':
    from fuzz.console import utf8_console
    utf8_console()
    sys.exit(main())
