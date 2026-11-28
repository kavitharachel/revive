"""
One-command, low-memory verification.

  python scripts\\verify_all.py            # all test files, one at a time
  python scripts\\verify_all.py --keep     # keep the scratch copy afterwards

What it does:
  1. Hashes the protected files (COBOL source/binary, golden files, test data,
     the four baseline test files).
  2. Copies the project to a fresh scratch directory (tests/test_differential.py
     writes cobol/input.dat and cobol/output.txt, so it must never run in place).
  3. Runs each test file in its own pytest process, sequentially, one worker,
     no cache, no bytecode. Waits for free RAM before each file.
  4. Re-hashes the protected files in the real project and fails if any changed.
  5. Writes evidence/test-results-<UTC timestamp>.json (never overwrites).
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)
from fuzz.oracle import cobc_version, free_mb  # noqa: E402

TEST_FILES = [
    'tests/test_differential.py', 'tests/test_property.py', 'tests/test_mutation.py', 'tests/test_server.py',
    'tests/test_fuzz_smoke.py', 'tests/test_mutation_engine.py', 'tests/test_phaseA_corrections.py',
    'tests/test_trace_api.py', 'tests/test_evidence_select.py', 'tests/test_counterfactual.py',
    'tests/test_casefile.py',
]
BASELINE_TESTS = TEST_FILES[:4]
PROTECTED = (['cobol/invoice.cob', 'cobol/invoice.exe', 'cobol/input.dat', 'cobol/output.txt']
             + [f'cobol/testdata/input_{s}.dat' for s in ('basic', 'edge', 'invalid', 'rounding')]
             + [f'golden/output_{s}.txt' for s in ('basic', 'edge', 'invalid', 'rounding')]
             + BASELINE_TESTS)
SKIP_DIRS = {'__pycache__', '.pytest_cache', 'backups', '.git'}


def sha(path: str) -> str | None:
    if not os.path.isfile(path):
        return None
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def hashes(root: str) -> dict:
    return {p: sha(os.path.join(root, p)) for p in PROTECTED}


def copy_project(dst: str) -> None:
    def ignore(d, names):
        return [n for n in names if n in SKIP_DIRS]
    shutil.copytree(ROOT, dst, ignore=ignore)


def wait_memory(min_mb: int, wait_s: int) -> int:
    end = time.monotonic() + wait_s
    while True:
        f = free_mb()
        if f < 0 or f >= min_mb or time.monotonic() >= end:
            return f
        time.sleep(5)


def _redact(s: str) -> str:
    """Privacy: evidence files are published, so failure tails must not carry the local
    home directory or the Windows user name (tracebacks and pytest tmp paths do)."""
    home = os.path.expanduser('~')
    user = os.path.basename(home)
    for h in (home, home.replace('\\', '/'), home.replace('\\', '\\\\')):
        s = s.replace(h, '~')
    return s.replace(f'pytest-of-{user}', 'pytest-of-<user>') if user else s


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--keep', action='store_true')
    ap.add_argument('--min-free-mb', type=int, default=700)
    ap.add_argument('--memory-wait', type=int, default=180)
    ap.add_argument('--files', nargs='*', default=TEST_FILES)
    a = ap.parse_args(argv)

    before = hashes(ROOT)
    scratch = tempfile.mkdtemp(prefix='revive_verify_')
    work = os.path.join(scratch, 'revive')
    copy_project(work)
    env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}
    results, t0 = [], time.perf_counter()
    try:
        for tf in a.files:
            fm = wait_memory(a.min_free_mb, a.memory_wait)
            if 0 <= fm < a.min_free_mb:
                results.append({'file': tf, 'status': 'NOT RUN', 'reason': f'free RAM {fm} MB < {a.min_free_mb} MB'})
                continue
            t1 = time.perf_counter()
            p = subprocess.run([sys.executable, '-m', 'pytest', tf, '-q', '-p', 'no:cacheprovider', '-rfE'],
                               cwd=work, env=env, capture_output=True, text=True, timeout=1200)
            tail = [_redact(ln) for ln in (p.stdout or '').strip().splitlines()[-12:]]
            summary = next((ln for ln in reversed(tail) if re.search(r'\d+ (passed|failed|error)', ln)), '')
            counts = {k: int(n) for n, k in re.findall(r'(\d+) (passed|failed|skipped|errors?|xfailed|xpassed)', summary)}
            results.append({'file': tf, 'status': 'PASS' if p.returncode == 0 else 'FAIL', 'exit_code': p.returncode,
                            'counts': counts, 'summary': summary.strip('= '), 'seconds': round(time.perf_counter() - t1, 2),
                            'free_mb_before': fm, 'tail': tail if p.returncode else []})
            print(f'{results[-1]["status"]:<5} {tf:<38} {summary.strip("= ")}')
    finally:
        if not a.keep:
            shutil.rmtree(scratch, ignore_errors=True)
    after = hashes(ROOT)
    changed = [k for k in PROTECTED if before[k] != after[k]]
    total = {k: sum(r.get('counts', {}).get(k, 0) for r in results) for k in ('passed', 'failed', 'skipped')}
    rep = {
        'tool': 'scripts/verify_all.py', 'observed': True,
        'utc': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'environment': {'python': sys.version.split()[0], 'cobc': cobc_version(), 'platform': sys.platform},
        'scratch_copy': True, 'files': results, 'totals': total,
        'all_passed': all(r['status'] == 'PASS' for r in results) and not changed,
        'protected_hashes': after, 'protected_changed': changed,
        'duration_seconds': round(time.perf_counter() - t0, 2),
        'reproduce': 'python scripts\\verify_all.py',
    }
    os.makedirs(os.path.join(ROOT, 'evidence'), exist_ok=True)
    out = os.path.join(ROOT, 'evidence', f'test-results-{rep["utc"].replace(":", "").replace("-", "")}.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(rep, f, indent=2)
    print(json.dumps({'totals': total, 'protected_changed': changed, 'all_passed': rep['all_passed']}))
    print('evidence:', os.path.relpath(out, ROOT))
    return 0 if rep['all_passed'] else 1


if __name__ == '__main__':
    from fuzz.console import utf8_console
    utf8_console()
    sys.exit(main())
