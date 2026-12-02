"""
Re-try every recorded card in the Migration Court and compare each ruling with the recorded verdict
(spec: migration-court R4.2). Nothing is copied from the recorded file except the case inputs
(minimal_records) and the card's port handle; the legacy program and the port are run again.

  python scripts\\court_all.py --pair cobol-python [--only M8 FIX-STALE_FOOTER]
  python scripts\\court_all.py --pair js-python      (needs Node.js; reports "not run" without it)

Writes evidence/court-<pair>-<UTC>.json (a new file). One heavy process at a time.
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from engine import challenge as eng  # noqa: E402
from engine import court  # noqa: E402
from engine.pairs import get_pair  # noqa: E402

RECORDED = {'cobol-python': 'challenge-results-20261129T014856Z.json',
            'js-python': 'challenge-results-js-python-20261128T133102Z.json'}


def recorded_run(pair_id: str) -> dict:
    with open(os.path.join(ROOT, 'evidence', RECORDED[pair_id]), encoding='utf-8') as f:
        return json.load(f)


def try_recorded_card(pair, row: dict) -> dict:
    rec = court.try_docket(pair, row['cases'], port=row['port'], label='court-' + row['port'])
    verdicts = [c['bench']['verdict'] for c in rec['cases']]
    worst = max(verdicts, key=eng.SEVERITY.get) if verdicts else 'NOT_DISTINGUISHED'
    return {'port': row['port'], 'recorded_verdict': row['verdict'], 'court_release_ruling': rec['release_ruling'],
            'court_equivalent_verdict': worst, 'agrees': worst == row['verdict'],
            'case_rulings': [c['ruling'] for c in rec['cases']],
            'record_sha256': [c['record_sha256'] for c in rec['cases']]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--pair', default='cobol-python', choices=sorted(RECORDED))
    ap.add_argument('--only', nargs='*')
    ap.add_argument('--out')
    a = ap.parse_args(argv)
    pair = get_pair(a.pair)
    run = recorded_run(a.pair)
    rows = [r for r in run['cards'] if not a.only or r['port'] in a.only]
    results = []
    for r in rows:
        res = try_recorded_card(pair, r)
        results.append(res)
        print(f"{res['port']:24} recorded={res['recorded_verdict']:20} court={res['court_release_ruling']:8} "
              f"agrees={res['agrees']}", flush=True)
    doc = {'tool': 'scripts/court_all.py', 'observed': True, 'schema': 'revive.court-run/1', 'pair': a.pair,
           'generated_utc': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
           'recorded_run': 'evidence/' + RECORDED[a.pair], 'cards_tried': len(results),
           'agree': sum(1 for x in results if x['agrees']),
           'disagree': [x['port'] for x in results if not x['agrees']],
           'results': results, 'reproduce': f'python scripts\\court_all.py --pair {a.pair}'}
    out = a.out or os.path.join(ROOT, 'evidence', 'court-%s-%s.json' % (
        a.pair, doc['generated_utc'].replace(':', '').replace('-', '')))
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(doc, f, indent=2)
    print(f"{doc['agree']}/{len(results)} rulings equal the recorded verdict; evidence:",
          os.path.relpath(out, ROOT).replace('\\', '/'))
    return 0 if not doc['disagree'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
