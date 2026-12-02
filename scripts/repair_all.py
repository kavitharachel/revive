"""
Run the repair loop (Court -> Repair -> independent Reverify -> counterexample -> human decision) on
EVERY regression card of the recorded challenge runs, and write
evidence/repair-loop-<pair>-<UTC>.json after each card (so an interrupted run keeps what it did).

  python scripts\\repair_all.py                       both pairs, every PORT_DEFECT card
  python scripts\\repair_all.py --pair js-python --only JM1,JM2
  python scripts\\repair_all.py --reverify-seconds 30

Numbers are published as they come out, including NO_REPAIR_FOUND and REJECTED. Nothing is released.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import platform
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from engine import loop  # noqa: E402
from engine.pairs import get_pair  # noqa: E402


def _atomic(path: str, obj) -> None:
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def tally(results: list[dict]) -> dict:
    t: dict[str, int] = {}
    for r in results:
        t[r['status']] = t.get(r['status'], 0) + 1
    t['exact_restore'] = sum(1 for r in results if (r.get('reveal') or {}).get('exact_restore'))
    t['alternative_repair'] = sum(1 for r in results if (r.get('reveal') or {}).get('alternative_repair'))
    return t


def run_pair(pair_id: str, only: set[str] | None, seconds: float, seed: int) -> str:
    pair = get_pair(pair_id)
    rec = loop.recorded(pair_id)
    cards = [c for c in rec['cards'] if c['verdict'] == 'PORT_DEFECT' and (not only or c['port'] in only)]
    utc = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out = os.path.join(ROOT, 'evidence', f'repair-loop-{pair_id}-{utc}.json')
    doc = {'schema': 'revive.repair-loop-run/1', 'tool': 'scripts/repair_all.py', 'observed': True, 'pair': pair_id,
           'utc': utc, 'recorded_run': loop.RECORDED[pair_id], 'reverify_seed': seed,
           'reverify_seconds': seconds, 'cards_expected': len(cards), 'complete': False,
           'environment': {'python': platform.python_version(), 'platform': platform.platform()},
           'rule': 'a repair is only proposed; release always needs a human decision', 'results': []}
    for i, card in enumerate(cards, 1):
        print(f'[{pair_id}] {i}/{len(cards)} {card["port"]} ...', flush=True)
        try:
            r = loop.run_card(pair, card['port'], card['cases'], reverify_seed=seed, reverify_seconds=seconds)
        except Exception as e:  # noqa: BLE001 - recorded, never hidden
            r = {'status': 'ERROR', 'error': f'{type(e).__name__}: {e}'[:400], 'reveal': {'port': card['port']}}
        r['card_port'] = card['port']
        doc['results'].append(r)
        doc['tally'] = tally(doc['results'])
        _atomic(out, doc)
        print(f'    -> {r["status"]} ({r.get("seconds")} s)', flush=True)
    doc['complete'] = True
    _atomic(out, doc)
    print(json.dumps(doc['tally']), flush=True)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--pair', choices=['cobol-python', 'js-python', 'both'], default='both')
    ap.add_argument('--only', default='')
    ap.add_argument('--reverify-seconds', type=float, default=45.0)
    ap.add_argument('--reverify-seed', type=int, default=7)
    a = ap.parse_args(argv)
    only = {x.strip() for x in a.only.split(',') if x.strip()} or None
    for pid in (['cobol-python', 'js-python'] if a.pair == 'both' else [a.pair]):
        print(run_pair(pid, only, a.reverify_seconds, a.reverify_seed), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
