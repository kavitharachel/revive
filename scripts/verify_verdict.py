"""
Re-check a saved Forensic Case File bundle on this machine.

  python scripts\\verify_verdict.py evidence\\casefiles\\<bundle>.json

Spec: .kiro/specs/forensic-case-file/ requirement 5.

1. Compares the source hashes recorded in the bundle with the current files.
2. Re-runs the case LIVE (real COBOL binary + isolated port runner).
3. Compares verdict, proof, causal switches and the SHA-256 of both outputs.

Exit 0 = everything reproduced. 1 = a result differs. 2 = a source file
changed since the bundle was made (re-running would test different code).
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from fuzz.casefile import SCHEMA, _sha_file, build_case_file  # noqa: E402

SOURCES = ['cobol/invoice.cob', 'cobol/invoice.exe', 'python/invoice.py', 'fuzz/legacy_switches.py']


def verify(bundle: dict) -> tuple[int, list[tuple[str, str, str, bool]]]:
    rows = []
    if bundle.get('schema') != SCHEMA:
        return 1, [('schema', str(bundle.get('schema')), SCHEMA, False)]
    rec = bundle['provenance']['sha256']
    src_ok = True
    for p in SOURCES:
        now = _sha_file(os.path.join(ROOT, *p.split('/')))
        ok = rec.get(p) == now
        src_ok &= ok
        rows.append((f'sha256 {p}', (rec.get(p) or '-')[:16], (now or '-')[:16], ok))
    if not src_ok:
        return 2, rows
    again = build_case_file(bundle['input']['records'], bundle.get('port', 'canonical'), bundle.get('label'))
    checks = [
        ('verdict', bundle['verdict'], again['verdict']),
        ('proof', bundle['counterfactual']['proof'], again['counterfactual']['proof']),
        ('causal switches', ','.join(bundle['counterfactual']['causal_switches']),
         ','.join(again['counterfactual']['causal_switches'])),
        ('COBOL output sha256', bundle['cobol']['sha256'], again['cobol']['sha256']),
        ('port output sha256', bundle['python']['sha256'], again['python']['sha256']),
        ('port source sha256', rec.get('port_under_test'), again['provenance']['sha256']['port_under_test']),
    ]
    for name, a, b in checks:
        rows.append((name, str(a)[:40], str(b)[:40], a == b))
    return (0 if all(r[3] for r in rows) else 1), rows


def main(argv) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    with open(argv[1], encoding='utf-8') as f:
        bundle = json.load(f)
    code, rows = verify(bundle)
    w = max(len(r[0]) for r in rows)
    print(f"{'check'.ljust(w)}  {'recorded':40}  {'now':40}  ok")
    for name, a, b, ok in rows:
        print(f'{name.ljust(w)}  {a:40}  {b:40}  {"yes" if ok else "NO"}')
    print({0: 'REPRODUCED', 1: 'NOT REPRODUCED', 2: 'SOURCE CHANGED - not re-run'}[code])
    return code


if __name__ == '__main__':
    from fuzz.console import utf8_console
    utf8_console()
    sys.exit(main(sys.argv))
