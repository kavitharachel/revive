"""
Prove two builds of invoice.exe behave identically (used when cobol/invoice.exe was
rebuilt on 2026-11-28 to stop embedding an absolute, user-specific source path).

For every input it compares, byte for byte: exit code, output.txt, stdout and stderr.
Inputs: the 4 golden scenarios, cobol/input.dat, every saved counterexample, and
150 valid + 150 adversarial generated batches (seed 2026). It also checks the
candidate build against the 4 golden output files.

  python scripts\\compare_binaries.py OLD.exe NEW.exe [--save]

Nothing in cobol/ or golden/ is modified: each build runs in its own temp folder.
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from fuzz.generator import make_case  # noqa: E402
from fuzz.oracle import TOOLS_BIN, cobc_version, cobol_env  # noqa: E402

SCENARIOS = ('basic', 'edge', 'invalid', 'rounding')


def _sha(path: str) -> str:
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def _workdir(exe: str) -> str:
    d = tempfile.mkdtemp(prefix='revive_bin_')
    shutil.copy2(exe, os.path.join(d, 'invoice.exe'))
    for dll in glob.glob(os.path.join(TOOLS_BIN, '*.dll')):
        shutil.copy2(dll, d)
    return d


def _run(d: str, records: list[str]):
    with open(os.path.join(d, 'input.dat'), 'w', encoding='ascii', newline='\n') as f:
        f.write(''.join(r + '\n' for r in records))
    out = os.path.join(d, 'output.txt')
    if os.path.exists(out):
        os.remove(out)
    r = subprocess.run([os.path.join(d, 'invoice.exe')], cwd=d, env=cobol_env(), capture_output=True, timeout=30)
    body = open(out, 'rb').read() if os.path.exists(out) else None
    return r.returncode, body, r.stdout, r.stderr


def _read(path: str) -> list[str]:
    with open(path, encoding='ascii', errors='replace') as f:
        return [ln.rstrip('\r\n') for ln in f]


def inputs() -> list[tuple[str, list[str]]]:
    files = sorted(glob.glob(os.path.join(ROOT, 'cobol', 'testdata', '*.dat'))) + \
        [os.path.join(ROOT, 'cobol', 'input.dat')] + \
        sorted(glob.glob(os.path.join(ROOT, 'evidence', 'counterexamples', '*.dat')))
    out = [(os.path.relpath(p, ROOT).replace('\\', '/'), _read(p)) for p in files]
    for prof in ('valid', 'adversarial'):
        out += [(f'generated:{prof}:s2026:i{i}', make_case(2026, i, prof)['records']) for i in range(150)]
    return out


def compare(old: str, new: str) -> dict:
    a, b = _workdir(old), _workdir(new)
    try:
        diffs, cases = [], inputs()
        for name, recs in cases:
            if _run(a, recs) != _run(b, recs):
                diffs.append(name)
        golden = {}
        for s in SCENARIOS:
            got = _run(b, _read(os.path.join(ROOT, 'cobol', 'testdata', f'input_{s}.dat')))[1]
            with open(os.path.join(ROOT, 'golden', f'output_{s}.txt'), 'rb') as f:
                golden[s] = got == f.read()
    finally:
        shutil.rmtree(a, ignore_errors=True)
        shutil.rmtree(b, ignore_errors=True)
    return {'tool': 'scripts/compare_binaries.py', 'observed': True,
            'utc': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'cobc': cobc_version(), 'old_sha256': _sha(old), 'new_sha256': _sha(new),
            'compared': ['exit code', 'output.txt bytes', 'stdout', 'stderr'],
            'inputs': len(cases), 'identical': len(cases) - len(diffs), 'different': diffs,
            'golden_exact_bytes': golden,
            'equivalent': not diffs and all(golden.values())}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('old')
    ap.add_argument('new')
    ap.add_argument('--save', action='store_true')
    a = ap.parse_args(argv)
    rep = compare(a.old, a.new)
    print(json.dumps({k: rep[k] for k in ('old_sha256', 'new_sha256', 'inputs', 'identical',
                                           'golden_exact_bytes', 'equivalent')}, indent=1))
    if a.save:
        p = os.path.join(ROOT, 'evidence', f'binary-equivalence-{rep["utc"].replace(":", "").replace("-", "")}.json')
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(rep, f, indent=2)
        print('evidence:', os.path.relpath(p, ROOT))
    return 0 if rep['equivalent'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
