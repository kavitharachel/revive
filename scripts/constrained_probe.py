#!/usr/bin/env python3
"""Measure the hosted REVIVE container under free-tier-like limits (written by Claude Code, 2026-12-01).

Used by .github/workflows/constrained-probe.yml, which starts the real deploy/Dockerfile image with
`docker run --cpus=0.1 --memory=512m` (the published Render free-plan size) on a free GitHub runner.
This is a SIMULATION of the CPU/RAM caps on GitHub's hardware, not a measurement on Render.

It plays every sealed card of one pair through the hosted HTTP API exactly as the UI does
(start -> poll status -> reveal), then times one live case file, and compares each verdict with the
recorded evidence file for that pair. It writes one JSON report; it never edits evidence.

    python scripts/constrained_probe.py --base http://127.0.0.1:8080 --pair cobol-python --out x.json
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECORDED = {'cobol-python': 'evidence/challenge-results-20261129T014856Z.json',
            'js-python': 'evidence/challenge-results-js-python-20261128T133102Z.json'}


def call(base, path, body=None, client='probe', timeout=300):
    h = {'Content-Type': 'application/json', 'X-Forwarded-For': client}
    req = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(),
                                 headers=h, method='GET' if body is None else 'POST')
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read() or b'{}'), time.time() - t0
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b'{}'), time.time() - t0
        except ValueError:
            return e.code, {}, time.time() - t0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', required=True)
    ap.add_argument('--pair', required=True, choices=sorted(RECORDED))
    ap.add_argument('--out', required=True)
    ap.add_argument('--cold-start-seconds', type=float, default=None)
    ap.add_argument('--limit', type=int, default=0, help='play only the first N cards (local smoke test)')
    a = ap.parse_args()

    with open(os.path.join(ROOT, RECORDED[a.pair]), encoding='utf-8') as f:
        recorded = {c['port']: c for c in json.load(f)['cards']}

    report = {'tool': 'scripts/constrained_probe.py', 'pair': a.pair, 'base': a.base,
              'limits': {'cpus': os.environ.get('PROBE_CPUS'), 'memory': os.environ.get('PROBE_MEMORY')},
              'runner': os.environ.get('RUNNER_NAME'), 'simulation_of': 'Render free plan size (0.1 CPU / 512 MB)',
              'not_measured': ['Render cold start (image pull + boot)', 'Render proxy timeouts', 'Render network'],
              'container_start_to_health_seconds': a.cold_start_seconds,
              'utc': dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ'), 'cards': []}

    code, deck, _ = call(a.base, f'/api/challenge/cards?pair={a.pair}')
    cards = [c['card'] if isinstance(c, dict) else c for c in deck.get('cards', [])] if code == 200 else []
    if not cards:
        code, deck, _ = call(a.base, '/api/challenge/cards')
        cards = [c['card'] if isinstance(c, dict) else c for c in deck.get('cards', [])]
    report['deck_size'] = len(cards)
    if a.limit:
        cards = cards[:a.limit]

    for i, card in enumerate(cards):
        client = f'10.0.{i // 200}.{i % 200 + 1}'      # one client per card: the courtesy rate limit is per client
        code, body, _ = call(a.base, '/api/challenge/start', {'card': card, 'pair': a.pair}, client)
        row = {'card': card, 'start_status': code}
        if code != 200:
            row['error'] = body.get('error')
            report['cards'].append(row)
            continue
        run, since, state, st, t0 = body.get('run'), 0, 'running', {}, time.time()
        while time.time() - t0 < 400:
            c2, st, _ = call(a.base, f'/api/challenge/status?run={run}&since={since}', client=client)
            state, since = st.get('state'), st.get('next', since)
            if state != 'running':
                break
            time.sleep(1.0)
        res = st.get('result') or {}
        c3, rv, _ = call(a.base, f'/api/challenge/reveal?run={run}', client=client)
        port = rv.get('port')
        rec = recorded.get(port, {})
        row.update({'state': state, 'verdict': res.get('verdict'), 'server_seconds': st.get('seconds'),
                    'wall_seconds': round(time.time() - t0, 1), 'port': port, 'outcome': rv.get('outcome'),
                    'recorded_verdict': rec.get('verdict'), 'recorded_seconds': rec.get('seconds'),
                    'matches_recorded': res.get('verdict') == rec.get('verdict')})
        report['cards'].append(row)
        print(json.dumps(row), flush=True)

    if a.pair == 'cobol-python':
        code, cx, _ = call(a.base, '/api/counterexample?file=manual-d4-line-total-wraps.dat')
        recs = cx.get('records') if code == 200 else None
        if recs:
            code, cf, secs = call(a.base, '/api/casefile', {'records': recs, 'label': 'manual-d4-line-total-wraps.dat'},
                                  client='10.9.9.9')
            report['casefile_d4'] = {'status': code, 'seconds': round(secs, 2),
                                     'verdict': (cf.get('verdict') or {}).get('verdict') if isinstance(cf.get('verdict'), dict) else cf.get('verdict')}

    rows = [r for r in report['cards'] if 'wall_seconds' in r]
    report['summary'] = {
        'cards_played': len(rows), 'cards_failed_to_start': len(report['cards']) - len(rows),
        'finished_done': sum(r['state'] == 'done' for r in rows),
        'matches_recorded': sum(bool(r['matches_recorded']) for r in rows),
        'max_wall_seconds': max((r['wall_seconds'] for r in rows), default=None),
        'over_60s': sum(r['wall_seconds'] > 60 for r in rows),
        'over_120s': sum(r['wall_seconds'] > 120 for r in rows),
    }
    with open(a.out, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2)
    print(json.dumps(report['summary']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
