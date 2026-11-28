"""
Build gate for a hosted (Linux) image: the image is valid ONLY if this exits 0.

  python3 scripts/linux_gate.py            # inside the container, after `cobc -x -o invoice invoice.cob`
  python scripts\\linux_gate.py            # also runs on Windows against invoice.exe (checks the gate itself)

A Linux build of cobol/invoice.cob is a DIFFERENT binary from cobol/invoice.exe, so equivalence is
not assumed. It must show, with the real binary:
  1. the 4 golden scenarios: output identical line for line to golden/output_<s>.txt;
  2. every case-file bundle in evidence/casefiles/ (not the historical folder): re-run live with
     the same verdict, proof, causal switches and SHA-256 of both outputs. The COBOL source, the
     port and the legacy switches must have the hashes recorded in the bundle; the binary hash is
     reported but not required to match (it is a different platform build);
  3. a Blind Challenge smoke test: M8 -> PORT_DEFECT and FIX-PIC9_8V99_WRAP -> APPROVED_DIVERGENCE.
Prints a JSON report; writes no files.
"""
from __future__ import annotations

import glob
import json
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from fuzz import cobol_platform as cp  # noqa: E402
from fuzz.casefile import _sha_file, build_case_file  # noqa: E402
from fuzz.oracle import CobolOracle, cobc_version  # noqa: E402

SCENARIOS = ('basic', 'edge', 'invalid', 'rounding')
SOURCES = ['cobol/invoice.cob', 'python/invoice.py', 'fuzz/legacy_switches.py']
SMOKE = {'M8': 'PORT_DEFECT', 'FIX-PIC9_8V99_WRAP': 'APPROVED_DIVERGENCE'}


def _lines(path: str) -> list[str]:
    with open(path, encoding='ascii') as f:
        return [ln.rstrip('\r\n') for ln in f]


def golden() -> list[dict]:
    out = []
    with CobolOracle() as o:
        for s in SCENARIOS:
            r = o.run(_lines(os.path.join(ROOT, 'cobol', 'testdata', f'input_{s}.dat')))
            want = _lines(os.path.join(ROOT, 'golden', f'output_{s}.txt'))
            out.append({'scenario': s, 'ok': r['lines'] == want, 'error': r['error']})
    return out


def bundles() -> list[dict]:
    out = []
    for p in sorted(glob.glob(os.path.join(ROOT, 'evidence', 'casefiles', '*.json'))):
        with open(p, encoding='utf-8') as f:
            b = json.load(f)
        rec = b['provenance']['sha256']
        src = {s: rec.get(s) == _sha_file(os.path.join(ROOT, *s.split('/'))) for s in SOURCES}
        row = {'bundle': os.path.basename(p), 'sources_match': all(src.values())}
        if row['sources_match']:
            a = build_case_file(b['input']['records'], b.get('port', 'canonical'), b.get('label'))
            row['checks'] = {
                'verdict': b['verdict'] == a['verdict'],
                'proof': b['counterfactual']['proof'] == a['counterfactual']['proof'],
                'causal_switches': b['counterfactual']['causal_switches'] == a['counterfactual']['causal_switches'],
                'cobol_output_sha256': b['cobol']['sha256'] == a['cobol']['sha256'],
                'port_output_sha256': b['python']['sha256'] == a['python']['sha256'],
            }
            row['verdict'] = a['verdict']
        row['ok'] = row['sources_match'] and all(row.get('checks', {}).values())
        out.append(row)
    return out


def smoke() -> list[dict]:
    from fuzz.challenge import card_table, run_card
    cards = {c['port']: c for c in card_table()}
    out = []
    for port, want in SMOKE.items():
        r = run_card(port, cards[port], time_limit=180.0)
        out.append({'port': port, 'expected': want, 'verdict': r['sealed']['verdict'],
                    'ok': r['sealed']['verdict'] == want})
    return out


def main() -> int:
    t0 = time.perf_counter()
    rep = {'tool': 'scripts/linux_gate.py', 'platform': 'windows' if cp.IS_WINDOWS else 'linux',
           'binary': os.path.relpath(cp.INVOICE_BIN, ROOT).replace('\\', '/'),
           'binary_sha256': _sha_file(cp.INVOICE_BIN), 'cobc': cobc_version()}
    rep['golden'] = golden()
    rep['bundles'] = bundles()
    rep['smoke'] = smoke()
    rep['ok'] = (all(g['ok'] for g in rep['golden']) and bool(rep['bundles'])
                 and all(b['ok'] for b in rep['bundles']) and all(s['ok'] for s in rep['smoke']))
    rep['seconds'] = round(time.perf_counter() - t0, 1)
    print(json.dumps(rep, indent=1))
    print('GATE', 'PASSED' if rep['ok'] else 'FAILED')
    return 0 if rep['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
