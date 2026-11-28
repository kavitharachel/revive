"""
Replay a saved counterexample through the real COBOL binary and the Python port.

  python fuzz\\replay.py evidence\\counterexamples\\<file>.dat

Exit code: 0 = outputs identical, 1 = difference found, 2 = usage / run error.
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from fuzz.compare import compare_case  # noqa: E402
from fuzz.oracle import CobolOracle, load_module  # noqa: E402


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    with open(argv[1], encoding='ascii') as f:
        records = [ln.rstrip('\r\n') for ln in f]
    with CobolOracle() as oracle:
        res = compare_case(oracle, load_module(), records)
    print(f'records: {len(records)}  verdict: {res["verdict"]}  categories: {res["categories"]}')
    if res.get('cobol_error') or res.get('python_error'):
        print('cobol_error :', res.get('cobol_error'))
        print('python_error:', res.get('python_error'))
    for d in res['diffs']:
        print(json.dumps({k: d[k] for k in ('category', 'kind', 'cobol', 'python', 'fields')}))
    return 0 if res['verdict'] == 'MATCH' else 1


if __name__ == '__main__':
    from fuzz.console import utf8_console
    utf8_console()
    sys.exit(main(sys.argv))
