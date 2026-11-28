"""
Fast verification run by the Kiro hook (.kiro/hooks/revive-verify.kiro.hook).

  python scripts\\hook_verify.py --trigger kiro-hook --file python/invoice.py
  python scripts\\hook_verify.py --trigger manual

Checks, in about 10-20 s, using the real COBOL binary:
  1. protected files (COBOL source/binary, test inputs, golden reports) still
     match the verified baseline (commit c000633, formerly 2fbb263; binary
     rebuilt 2026-11-28, see evidence/binary-equivalence-20261128T042938Z.json);
  2. the port reproduces all 4 golden reports;
  3. Forensic Case File verdicts for 4 pinned cases are unchanged
     (FAITHFUL, D4 PROVEN, D5 PROVEN, M8 PORT_DEFECT).
Every run appends one JSON record to evidence/hook-runs/ with the trigger
label, so a hook firing leaves a dated trace. The trigger label is whatever the
caller passes; it is evidence of a hook only when written by the hook.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from fuzz.casefile import build_case_file  # noqa: E402
from fuzz.oracle import CobolOracle, sha256_file  # noqa: E402
from fuzz.shadow_worker import run_variants  # noqa: E402

CX = os.path.join(ROOT, 'evidence', 'counterexamples')
PINNED = [
    ('cobol/testdata/input_basic.dat', 'canonical', 'FAITHFUL'),
    ('evidence/counterexamples/manual-d4-line-total-wraps.dat', 'canonical', 'APPROVED_DIVERGENCE'),
    ('evidence/counterexamples/manual-d5-overflow-stale-footer.dat', 'canonical', 'APPROVED_DIVERGENCE'),
    ('evidence/counterexamples/mut-M8-s2026.dat', 'M8', 'PORT_DEFECT'),
]


def _lines(p):
    with open(os.path.join(ROOT, *p.split('/')), encoding='ascii') as f:
        return [ln.rstrip('\r\n') for ln in f]


# SHA-256 of the protected files at the verified baseline (commit c000633, the same tree
# as the former 2fbb263; identical to the 2026-11-13 baseline manifest kept outside git).
# One deliberate change: cobol/invoice.exe was rebuilt on 2026-11-28 from the UNCHANGED
# invoice.cob with a relative source path (the old build embedded a user-specific path).
# Previous build: b3575ef5cf3d7f94fe21d89ae3c01d554ef6e0780b2fa6f0390e2c1e8b7cda12.
# Identical behaviour on 372 inputs + 4 golden files: evidence/binary-equivalence-20261128T042938Z.json
PROTECTED_SHA256 = {
    'cobol/invoice.cob': 'c8287b7e539f71c620ae9fb63372621e889b9087ce5e7b7be41ddb9eb6250183',
    'cobol/invoice.exe': 'dee24e53af80e0e719058f42e2701ef784e67c918372ff79e3eb3b4c5fa88aac',
    'cobol/testdata/input_basic.dat': '5d067b7b67c4354a3d867c3f035bad73c144d47b68133ac4ab93cadb94ca1ddc',
    'cobol/testdata/input_edge.dat': 'cd3a0fa2acb815e88f9e0415e342aa2f44812ec8335d8a582313bbcd23a9a404',
    'cobol/testdata/input_invalid.dat': '620f4a85243d01eff5838bc4f9092f8979d6ee7782ccc2bd8e8976496b6792f7',
    'cobol/testdata/input_rounding.dat': 'ea8f115f0935c899dd975cd5a58241ef7b98af1c32cc49ef05ebc177a95e5810',
    'golden/output_basic.txt': 'aad096d56216caab88cab8e60da01601826b9a517dbc387d7d47340e1584d647',
    'golden/output_edge.txt': 'f62e8e448e7f419da5ee4ee901b55038bb8c2c43eab768112346bb96a3bf786d',
    'golden/output_invalid.txt': '4f3a2efa143598e2ded5388f03af9d6d746163b99e8206c6835147b508a964eb',
    'golden/output_rounding.txt': 'cab095fbc34126445259adb88c758b874f3c62b6d64baef824ec9d8a68e54512',
}


def manifest_check() -> list[dict]:
    out = []
    for rel, want in PROTECTED_SHA256.items():
        p = os.path.join(ROOT, *rel.split('/'))
        now = sha256_file(p) if os.path.isfile(p) else None
        out.append({'file': rel, 'ok': bool(now) and now.lower() == want})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--trigger', default='manual')
    ap.add_argument('--file', default=None, help='file whose edit triggered the run')
    a = ap.parse_args(argv)
    t0 = time.time()
    checks = []

    man = manifest_check()
    checks.append({'check': 'protected COBOL + golden files match baseline c000633 (rebuilt binary pinned)',
                   'pass': bool(man) and all(m['ok'] for m in man),
                   'detail': f"{sum(m['ok'] for m in man)}/{len(man)}"})

    names = ['basic', 'edge', 'invalid', 'rounding']
    r = run_variants([{'id': n, 'switches': [], 'records': _lines(f'cobol/testdata/input_{n}.dat')} for n in names])
    gold = {res['id']: res['lines'] == _lines(f"golden/output_{res['id']}.txt") for res in r['results']}
    checks.append({'check': 'port reproduces 4 golden reports', 'pass': all(gold.values()), 'detail': gold})

    with CobolOracle() as o:
        for path, port, want in PINNED:
            c = build_case_file(_lines(path), port, os.path.basename(path), oracle=o)
            checks.append({'check': f'case file {os.path.basename(path)} [{port}] -> {want}',
                           'pass': c['verdict'] == want,
                           'detail': f"{c['verdict']} / {c['counterfactual']['proof']} / "
                                     f"{','.join(c['counterfactual']['causal_rules']) or '-'}"})

    utc = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    rec = {'tool': 'scripts/hook_verify.py', 'observed': True, 'utc': utc, 'trigger': a.trigger,
           'trigger_file': a.file, 'duration_seconds': round(time.time() - t0, 1),
           'invoice_py_sha256': sha256_file(os.path.join(ROOT, 'python', 'invoice.py')),
           'checks': checks, 'all_passed': all(c['pass'] for c in checks)}
    out_dir = os.path.join(ROOT, 'evidence', 'hook-runs')
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f'hook-{utc}-{re.sub(r"[^A-Za-z0-9_-]", "-", a.trigger)[:30]}.json')
    with open(out, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(rec, f, indent=2)
    for c in checks:
        print(('PASS ' if c['pass'] else 'FAIL ') + c['check'] + f"  ({c['detail']})")
    print('evidence:', os.path.relpath(out, ROOT))
    return 0 if rec['all_passed'] else 1


if __name__ == '__main__':
    from fuzz.console import utf8_console
    utf8_console()
    sys.exit(main())
