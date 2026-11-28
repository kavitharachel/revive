"""
Run every Blind Challenge card once and save the ACTUAL results
(spec: .kiro/specs/blind-defect-challenge/ requirement 7).

  python scripts\\challenge_all.py                    # all 27 cards, one subprocess per card
  python scripts\\challenge_all.py --only M8 M20      # a subset
  python scripts\\challenge_all.py --resume <run-dir> # continue an interrupted run

Memory-safe by design (8 GB laptop):
  * each card runs in its OWN Python subprocess, so the oracle, temp dirs and loaded port are
    released when the card ends;
  * each card's result is written to <run-dir>/<port>.json the moment it finishes (atomic
    rename), so an interruption never destroys completed evidence;
  * the run dir records a FINGERPRINT (sha256 of every source file that can change a result, plus
    seed, plan and time limit). --resume reuses completed cards only if the fingerprint is
    unchanged; otherwise it refuses.
  * before each card the free memory is checked; below --min-free-mb the run stops cleanly
    (resume later).

At the end evidence/challenge-results-<UTC>.json is written from the per-card files.
Nothing is retried or edited: a missed or unresolved card is reported as such.
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import hashlib
import json
import os
import subprocess
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from fuzz.challenge import DEFAULT_PLAN, EQUIVALENT, card_table, run_card  # noqa: E402
from fuzz.oracle import INVOICE_EXE, INVOICE_PY, cobc_version, free_mb, sha256_file  # noqa: E402

FINGERPRINT_FILES = (['python/invoice.py', 'mutations/catalog.py', 'evidence/declared-fixes-ledger.json',
                      'cobol/invoice.cob', os.path.relpath(INVOICE_EXE, ROOT)]
                     + sorted(os.path.relpath(p, ROOT) for p in glob.glob(os.path.join(ROOT, 'fuzz', '*.py'))))


def fingerprint(seed: int, time_limit: float) -> dict:
    files = {}
    for rel in FINGERPRINT_FILES:
        files[rel.replace('\\', '/')] = sha256_file(os.path.join(ROOT, rel))
    cfg = {'seed': seed, 'plan': DEFAULT_PLAN, 'time_limit_seconds_per_card': time_limit}
    blob = json.dumps({'files': files, 'config': cfg}, sort_keys=True).encode()
    return {'sha256': hashlib.sha256(blob).hexdigest(), 'files': files, 'config': cfg}


def _atomic_json(path: str, obj) -> None:
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(obj, f, indent=2)
    os.replace(tmp, path)


def one_card(port: str, seed: int, time_limit: float, out: str) -> int:
    """Child process: run one card and persist its row."""
    card = next(c for c in card_table() if c['port'] == port)
    t1 = time.perf_counter()
    r = run_card(port, card, seed=seed, time_limit=time_limit)
    s, rv = r['sealed'], r['reveal']
    first = s['cases'][0] if s['cases'] else {}
    row = {'port': port, 'kind': card['kind'], 'equivalent': bool(card.get('equivalent')),
           'title': card['title'], 'expected': card['expected'],
           'verdict': s['verdict'], 'outcome': rv['outcome'], 'golden': s['golden'],
           'golden_all_pass': s['golden_all_pass'],
           'cases_run': s['cases_run'], 'by_strategy': s['by_strategy'], 'cobol_runs': s['cobol_runs'],
           'discrepancies_found': s['discrepancies_found'], 'stop_reason': s['stop_reason'],
           'first_found_by': first.get('strategy'), 'first_found_at_case': first.get('found_at_case'),
           'shrink': first.get('shrink'),
           'cases': [{'strategy': x['strategy'], 'found_at_case': x['found_at_case'], 'verdict': x['verdict'],
                      'verdict_reason': x.get('verdict_reason'), 'ledger_rules_input': x['ledger_rules_input'],
                      'shrink': x['shrink'], 'money': x['money'][:3], 'minimal_records': x['minimal_records']}
                     for x in s['cases']],
           'seconds': round(time.perf_counter() - t1, 1), 'free_mb_after': free_mb(),
           'finished_utc': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}
    _atomic_json(out, row)
    return 0


def category(row: dict) -> str:
    return row['outcome'].split(' (')[0]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', nargs='*')
    ap.add_argument('--seed', type=int, default=2026)
    ap.add_argument('--time-limit', type=float, default=120.0)
    ap.add_argument('--resume', help='existing run directory to continue')
    ap.add_argument('--min-free-mb', type=int, default=350)
    ap.add_argument('--card', help=argparse.SUPPRESS)
    ap.add_argument('--out', help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if a.card:
        return one_card(a.card, a.seed, a.time_limit, a.out)

    fp = fingerprint(a.seed, a.time_limit)
    if a.resume:
        run_dir = os.path.abspath(a.resume)
        with open(os.path.join(run_dir, 'fingerprint.json'), encoding='utf-8') as f:
            old = json.load(f)
        if old['sha256'] != fp['sha256']:
            changed = sorted(k for k in fp['files'] if fp['files'][k] != old['files'].get(k))
            print('REFUSED: code or configuration changed since this run started:', changed or 'config')
            return 2
    else:
        stamp = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        run_dir = os.path.join(ROOT, 'evidence', 'challenge-runs', stamp)
        os.makedirs(run_dir)
        _atomic_json(os.path.join(run_dir, 'fingerprint.json'), fp)
    cards = [c for c in card_table() if not a.only or c['port'] in a.only]
    t0 = time.perf_counter()
    for c in cards:
        out = os.path.join(run_dir, c['port'] + '.json')
        if os.path.exists(out):
            print(f"{c['port']:22} (already done in this run)", flush=True)
            continue
        fm = free_mb()
        if fm and fm < a.min_free_mb:
            print(f'STOPPED: only {fm} MB free (< {a.min_free_mb}). Resume with --resume {run_dir}')
            return 3
        p = subprocess.run([sys.executable, os.path.abspath(__file__), '--card', c['port'], '--out', out,
                            '--seed', str(a.seed), '--time-limit', str(a.time_limit)], cwd=ROOT)
        if p.returncode != 0 or not os.path.exists(out):
            print(f"{c['port']:22} CHILD FAILED (exit {p.returncode}); resume with --resume {run_dir}")
            return 4
        with open(out, encoding='utf-8') as f:
            row = json.load(f)
        print(f"{c['port']:22} {row['verdict']:20} {row['outcome']:60} golden={row['golden_all_pass']!s:5} "
              f"cases={row['cases_run']:3} by={row['first_found_by']} {row['seconds']}s free={row['free_mb_after']}MB",
              flush=True)

    rows = []
    for c in card_table():
        path = os.path.join(run_dir, c['port'] + '.json')
        if os.path.exists(path) and (not a.only or c['port'] in a.only):
            with open(path, encoding='utf-8') as f:
                rows.append(json.load(f))
    tally: dict[str, int] = {}
    for r in rows:
        tally[category(r)] = tally.get(category(r), 0) + 1
    groups = {
        'regressions_caught': [r['port'] for r in rows if r['kind'] == 'regression' and not r['equivalent'] and r['verdict'] == 'PORT_DEFECT'],
        'regressions_missed': [r['port'] for r in rows if r['kind'] == 'regression' and not r['equivalent'] and r['verdict'] in ('APPROVED_DIVERGENCE', 'NOT_DISTINGUISHED')],
        'equivalent_mutants': {r['port']: r['verdict'] for r in rows if r['equivalent']},
        'unresolved_held_for_review': [r['port'] for r in rows if r['verdict'] == 'UNRESOLVED'],
        'approved_recognised': [r['port'] for r in rows if r['kind'] == 'approved' and r['verdict'] == 'APPROVED_DIVERGENCE'],
        'false_alarms': [r['port'] for r in rows if category(r) == 'FALSE ALARM'],
        'not_triggered': [r['port'] for r in rows if category(r) == 'NOT TRIGGERED'],
        'golden_tests_would_ship': [r['port'] for r in rows if r['golden_all_pass'] and r['kind'] == 'regression' and not r['equivalent']],
    }
    rep = {'tool': 'scripts/challenge_all.py', 'observed': True, 'mode': 'LIVE LOCAL EXECUTION',
           'utc': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'seed': a.seed,
           'plan': DEFAULT_PLAN, 'time_limit_seconds_per_card': a.time_limit,
           'run_dir': os.path.relpath(run_dir, ROOT).replace('\\', '/'), 'fingerprint_sha256': fp['sha256'],
           'complete': len(rows) == len(cards), 'cards_expected': len(cards), 'cards_recorded': len(rows),
           'environment': {'cobc': cobc_version(), 'python': sys.version.split()[0]},
           'hashes': {'invoice.exe': sha256_file(INVOICE_EXE), 'invoice.py': sha256_file(INVOICE_PY)},
           'equivalent_mutants_declared': sorted(EQUIVALENT),
           'cards': rows, 'tally': tally, 'groups': groups,
           'aggregation_seconds_this_invocation': round(time.perf_counter() - t0, 1),
           'reproduce': 'python scripts\\challenge_all.py'}
    out = os.path.join(ROOT, 'evidence', f'challenge-results-{rep["utc"].replace(":", "").replace("-", "")}.json')
    _atomic_json(out, rep)
    print(json.dumps(tally))
    print(json.dumps(groups, indent=1))
    print('evidence:', os.path.relpath(out, ROOT))
    return 0


if __name__ == '__main__':
    from fuzz.console import utf8_console
    utf8_console()
    raise SystemExit(main())
