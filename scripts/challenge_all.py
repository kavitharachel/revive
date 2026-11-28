"""
Run every Blind Challenge card once and save the ACTUAL results
(spec: .kiro/specs/blind-defect-challenge/ requirement 7).

  python scripts\\challenge_all.py            # all cards, one at a time
  python scripts\\challenge_all.py --only M8 FIX-STALE_FOOTER

Writes evidence/challenge-results-<UTC>.json. Nothing is retried or edited after the run:
a missed or unresolved card is reported as such.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from fuzz.challenge import DEFAULT_PLAN, card_table, run_card  # noqa: E402
from fuzz.oracle import INVOICE_EXE, INVOICE_PY, cobc_version, free_mb, sha256_file  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', nargs='*')
    ap.add_argument('--seed', type=int, default=2026)
    ap.add_argument('--time-limit', type=float, default=120.0)
    a = ap.parse_args(argv)
    cards = [c for c in card_table() if not a.only or c['port'] in a.only]
    rows, t0 = [], time.perf_counter()
    for c in cards:
        t1 = time.perf_counter()
        r = run_card(c['port'], c, seed=a.seed, time_limit=a.time_limit)
        s, rv = r['sealed'], r['reveal']
        first = s['cases'][0] if s['cases'] else {}
        row = {'port': c['port'], 'kind': c['kind'], 'title': c['title'], 'expected': c['expected'],
               'verdict': s['verdict'], 'outcome': rv['outcome'], 'golden_all_pass': s['golden_all_pass'],
               'cases_run': s['cases_run'], 'cobol_runs': s['cobol_runs'],
               'discrepancies_found': s['discrepancies_found'], 'stop_reason': s['stop_reason'],
               'first_found_by': first.get('strategy'), 'first_found_at_case': first.get('found_at_case'),
               'shrink': first.get('shrink'), 'case_verdicts': [x['verdict'] for x in s['cases']],
               'money_first_case': first.get('money', [])[:3],
               'minimal_records_first_case': first.get('minimal_records'),
               'seconds': round(time.perf_counter() - t1, 1), 'free_mb_after': free_mb()}
        rows.append(row)
        print(f"{c['port']:22} {row['verdict']:20} {row['outcome']:55} golden={row['golden_all_pass']!s:5} "
              f"cases={row['cases_run']:3} by={row['first_found_by']} {row['seconds']}s", flush=True)
    tally: dict[str, int] = {}
    for r in rows:
        tally[r['outcome'].split(' (')[0]] = tally.get(r['outcome'].split(' (')[0], 0) + 1
    rep = {'tool': 'scripts/challenge_all.py', 'observed': True, 'mode': 'LIVE LOCAL EXECUTION',
           'utc': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'seed': a.seed,
           'plan': DEFAULT_PLAN, 'time_limit_seconds_per_card': a.time_limit,
           'environment': {'cobc': cobc_version(), 'python': sys.version.split()[0]},
           'hashes': {'invoice.exe': sha256_file(INVOICE_EXE), 'invoice.py': sha256_file(INVOICE_PY)},
           'cards': rows, 'tally': tally, 'duration_seconds': round(time.perf_counter() - t0, 1),
           'reproduce': 'python scripts\\challenge_all.py'}
    out = os.path.join(ROOT, 'evidence', f'challenge-results-{rep["utc"].replace(":", "").replace("-", "")}.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(rep, f, indent=2)
    print(json.dumps(tally))
    print('evidence:', os.path.relpath(out, ROOT))
    return 0


if __name__ == '__main__':
    from fuzz.console import utf8_console
    utf8_console()
    raise SystemExit(main())
