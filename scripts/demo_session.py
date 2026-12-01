#!/usr/bin/env python3
"""Deterministic demo session for recording (written by Claude Code, 2026-12-01).

The normal server deals the sealed deck in a NEW random order on every start (blind play). For a
recorded demo the order must be the same at rehearsal and at recording. This launcher starts the
unchanged server (server.py is imported, not edited) with the deck dealt from a fixed seed.
Discovery itself already uses the fixed seed 2026, so each card's verdict, minimal counterexample
and money table are reproducible.

Honesty: the presenter knows the deck order (it is printed below), so say so in the video
("deck order fixed for this recording"). The ENGINE is still never told what a card contains:
it sees only the build, exactly as in blind play.

    python scripts/demo_session.py --sheet                 # print the presenter's run sheet
    python scripts/demo_session.py                         # serve on 127.0.0.1:7878 (LIVE)
    python scripts/demo_session.py --rehearse 02 05 ...    # play those COBOL cards in TWO fresh server
                                                           # processes; write evidence/demo-rehearsal-*.json
Options: --deck-seed N (default 1202), --pair js-python for --rehearse, --port.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def seeded_server(seed: int):
    import server
    server.CHALLENGE = server.ChallengeHost(seed=seed)
    return server


def sheet(seed: int) -> dict:
    srv = seeded_server(seed)
    out = {}
    for pid in ('cobol-python', 'js-python'):
        deck = srv.CHALLENGE.cards(pid)
        out[pid] = {k: v['port'] if isinstance(v, dict) else v for k, v in sorted(deck.items())}
    return out


def _call(base, path, body=None):
    req = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(),
                                 headers={'Content-Type': 'application/json'}, method='GET' if body is None else 'POST')
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())


def play(base, pair, card):
    run = _call(base, '/api/challenge/start', {'card': card, 'pair': pair})['run']
    since, st = 0, {}
    while True:
        st = _call(base, f'/api/challenge/status?run={run}&since={since}')
        since = st.get('next', since)
        if st.get('state') != 'running':
            break
        time.sleep(0.5)
    res = st.get('result') or {}
    rv = _call(base, f'/api/challenge/reveal?run={run}')
    cases = res.get('cases') or []
    return {'card': card, 'verdict': res.get('verdict'), 'port': rv.get('port'), 'outcome': rv.get('outcome'),
            'minimal_records': [c.get('minimal_records') for c in cases],
            'money': [c.get('money') for c in cases], 'seconds': st.get('seconds')}


def rehearse(seed: int, pair: str, cards: list[str], port: int) -> int:
    rounds = []
    for k in range(2):
        p = subprocess.Popen([sys.executable, os.path.abspath(__file__), '--deck-seed', str(seed), '--port', str(port)],
                             cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        base = f'http://127.0.0.1:{port}'
        try:
            for _ in range(60):
                try:
                    _call(base, '/health')
                    break
                except Exception:
                    time.sleep(0.5)
            rounds.append([play(base, pair, f'card-{c.zfill(2)}') for c in cards])
        finally:
            p.terminate()
            p.wait(timeout=10)
    strip = lambda r: [{k: v for k, v in x.items() if k != 'seconds'} for x in r]
    same = strip(rounds[0]) == strip(rounds[1])
    utc = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    rep = {'tool': 'scripts/demo_session.py --rehearse', 'observed': True, 'utc': utc, 'deck_seed': seed,
           'discovery_seed': 2026, 'pair': pair, 'cards': cards, 'two_fresh_server_processes': True,
           'identical_outcomes': same, 'round_1': rounds[0], 'round_2': rounds[1]}
    path = os.path.join(ROOT, 'evidence', f'demo-rehearsal-{pair}-{utc}.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(rep, f, indent=2)
    for r in rounds[0]:
        print(f"{r['card']}: {r['port']} -> {r['verdict']} ({r['outcome']})")
    print('identical across two fresh server processes:', same, '->', os.path.relpath(path, ROOT))
    return 0 if same else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--deck-seed', type=int, default=1202)
    ap.add_argument('--port', type=int, default=7878)
    ap.add_argument('--sheet', action='store_true')
    ap.add_argument('--rehearse', nargs='+', metavar='CARD')
    ap.add_argument('--pair', default='cobol-python', choices=['cobol-python', 'js-python'])
    a = ap.parse_args()
    if a.sheet:
        print(json.dumps(sheet(a.deck_seed), indent=2))
        return 0
    if a.rehearse:
        return rehearse(a.deck_seed, a.pair, a.rehearse, a.port + 1 if a.port == 7878 else a.port)
    srv = seeded_server(a.deck_seed)
    from fuzz.console import utf8_console
    utf8_console()
    print(f'DEMO SESSION: deck order fixed by seed {a.deck_seed} (the engine is not told card contents)')
    srv.main(a.port, '127.0.0.1', False)
    return 0


if __name__ == '__main__':
    sys.exit(main())
