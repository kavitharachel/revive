"""
Capture the golden outputs of the js-python pair from the REAL legacy JavaScript (Node.js).

  python scripts\js_golden.py          # writes pairs/js_pricing/golden/output_<s>.json

Each file records the Node.js version and the SHA-256 of the legacy source and of the input.
No expected value is typed by hand.
"""
import datetime as dt
import hashlib
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)
from engine.node_oracle import NodeOracle, node_version  # noqa: E402
from pairs.js_pricing.adapter import LEGACY, SCENARIOS, PAIR  # noqa: E402


def sha(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


with NodeOracle(os.path.join(ROOT, LEGACY), 'priceOrders') as o:
    for s in SCENARIOS:
        inp = os.path.join(ROOT, 'pairs', 'js_pricing', 'testdata', f'input_{s}.csv')
        res = o.run(PAIR.golden_input(s))
        assert res['error'] is None, res
        rep = {'scenario': s, 'captured_utc': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
               'runtime': 'Node.js ' + node_version(), 'legacy_sha256': sha(os.path.join(ROOT, LEGACY)),
               'input_sha256': sha(inp), 'lines': res['lines']}
        with open(os.path.join(ROOT, 'pairs', 'js_pricing', 'golden', f'output_{s}.json'), 'w', encoding='utf-8') as f:
            json.dump(rep, f, indent=1)
        print(s, len(res['lines']), 'lines')
