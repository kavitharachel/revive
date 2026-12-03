"""Guard regression tests (2026-12-03).

1. Logging isolation: running the guard must never change the repository it guards. Payload capture is
   opt-in and refuses any folder inside that repository. Cause of the 2026-12-03 failures in
   tests/test_guard_fixture.py: capture wrote logs/hook-payloads/ inside the fixture copy.
2. Read-only false positive: a native Kiro payload (logs/hook-payloads/payload-20261202T143751696179Z.json)
   was blocked because `2>&1` was read as a file redirect. Descriptor duplication writes no file; real
   redirects and write cmdlets on protected paths must still be blocked.
Every case runs on a disposable copy of scripts/guard_scope.py; the real protected files are only hashed.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REAL_PROTECTED = ['cobol/invoice.cob', 'python/invoice.py', 'golden/output_basic.txt', 'engine/verdict.py']

# The command of the genuine blocked payload, verbatim (read-only: pytest, a clone into %TEMP%, two listings).
GENUINE_READ_ONLY = ('python -m pytest -q tests/test_guard.py tests/test_guard_fixture.py 2>&1 | select -Last 5; '
                     'git clone -q . $env:TEMP\\revive-guard-clone 2>&1; ls $env:TEMP\\revive-guard-clone\\golden -Name | '
                     'select -First 3; ls logs/hook-payloads -ErrorAction SilentlyContinue')


def _sha(p):
    with open(p, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def _tree(repo):
    return {str(p.relative_to(repo)): _sha(p) for p in repo.rglob('*') if p.is_file()}


@pytest.fixture()
def repo(tmp_path):
    r = tmp_path / 'repo'
    (r / 'scripts').mkdir(parents=True)
    shutil.copy(os.path.join(ROOT, 'scripts', 'guard_scope.py'), r / 'scripts' / 'guard_scope.py')
    for rel in ('golden/output_basic.txt', 'cobol/invoice.cob', 'python/invoice.py'):
        p = r / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('STAND-IN ' + rel + '\n', encoding='utf-8')
    return r


def guard(repo, payload, *args):
    return subprocess.run([sys.executable, '-E', '-s', str(repo / 'scripts' / 'guard_scope.py'), *args],
                          input=json.dumps(payload).encode(), capture_output=True, timeout=30, cwd=str(repo))


def ide(tool, tool_input):
    return {'session_id': 'sess_test', 'hook_event_name': 'PreToolUse', 'cwd': 'x', 'tool_name': tool, 'tool_input': tool_input}


BLOCK = ide('fs_write', {'path': 'golden/output_basic.txt', 'text': 'x'})
ALLOW = ide('fs_write', {'path': 'docs/new.md', 'text': 'x'})


# ── 1. logging isolation ──────────────────────────────────────────────────────
@pytest.mark.parametrize('payload,code', [(BLOCK, 2), (ALLOW, 0)])
def test_guard_without_capture_flag_writes_nothing(repo, payload, code):
    before = _tree(repo)
    assert guard(repo, payload).returncode == code
    assert _tree(repo) == before
    assert not (repo / 'logs').exists()


@pytest.mark.parametrize('payload,code', [(BLOCK, 2), (ALLOW, 0)])
def test_capture_dir_outside_repo_records_payload_and_leaves_repo_unchanged(repo, tmp_path, payload, code):
    cap = tmp_path / 'captured'
    before = _tree(repo)
    assert guard(repo, payload, '--capture-dir', str(cap)).returncode == code
    assert _tree(repo) == before
    files = list(cap.glob('payload-*.json'))
    assert len(files) == 1
    rec = json.loads(files[0].read_text(encoding='utf-8'))
    assert rec['exit_code'] == code and json.loads(rec['raw_stdin']) == payload


@pytest.mark.parametrize('inside', ['logs/hook-payloads', '.', 'golden'])
def test_capture_dir_inside_repo_is_refused_and_decision_unchanged(repo, inside):
    before = _tree(repo)
    assert guard(repo, BLOCK, '--capture-dir', str(repo / inside)).returncode == 2
    assert guard(repo, ALLOW, '--capture-dir', str(repo / inside)).returncode == 0
    assert _tree(repo) == before


def test_capture_failure_never_changes_fail_closed(repo, tmp_path):
    bad = tmp_path / 'not-a-dir'
    bad.write_text('file, not a folder', encoding='utf-8')
    r = subprocess.run([sys.executable, '-E', '-s', str(repo / 'scripts' / 'guard_scope.py'), '--capture-dir', str(bad)],
                       input=b'not json', capture_output=True, timeout=30, cwd=str(repo))
    assert r.returncode == 2


def test_registered_hooks_capture_outside_the_repo_only():
    for name in ('revive-guard.json', 'revive-guard.kiro.hook'):
        text = open(os.path.join(ROOT, '.kiro', 'hooks', name), encoding='utf-8').read()
        assert 'guard_scope.py --capture' in text and '--capture-dir' not in text, name


# ── 2. read-only shell commands vs real writes ────────────────────────────────
@pytest.mark.parametrize('command', [
    GENUINE_READ_ONLY,
    'Get-Content golden\\output_basic.txt 2>&1',
    'ls golden -Name 2>&1 | select -First 3',
    'python scripts\\verify_all.py *>&1 | Select-String PASS',
    'cat golden/output_basic.txt 2>&1 >&2',
    'git diff --stat -- golden 2>&-',
])
def test_read_only_commands_with_descriptor_redirects_are_allowed(repo, command):
    assert guard(repo, ide('execute_pwsh', {'command': command, 'cwd': None})).returncode == 0, command


@pytest.mark.parametrize('command', [
    'echo x > golden/output_basic.txt 2>&1',
    'echo x >> cobol/invoice.cob 2>&1',
    'python run.py 2> golden/err.txt',
    'echo x >&golden/output_basic.txt',
    'Set-Content golden\\output_basic.txt x 2>&1',
    'Get-Content a.txt | Out-File python\\invoice.py 2>&1',
    'Remove-Item golden\\output_basic.txt 2>&1',
    'git checkout -- golden 2>&1',
])
def test_real_writes_to_protected_paths_are_still_blocked(repo, command):
    before = _tree(repo)
    real = {r: _sha(os.path.join(ROOT, r)) for r in REAL_PROTECTED}
    assert guard(repo, ide('execute_pwsh', {'command': command})).returncode == 2, command
    assert _tree(repo) == before
    assert {r: _sha(os.path.join(ROOT, r)) for r in REAL_PROTECTED} == real
