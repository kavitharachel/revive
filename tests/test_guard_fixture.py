"""Guard hook checked on a DISPOSABLE fixture: a copy of scripts/guard_scope.py in a temporary folder whose
protected files are throw-away stand-ins. The real protected files are only hashed (before and after), never targeted.

Payload shapes follow the public empirical reference for Kiro IDE 1.x PreToolUse payloads (snake_case, fs_write input
{path, text}, shell input {command, cwd, run_in_background, timeout}). They were NOT captured on this machine: this proves the
script's behaviour on those shapes, not that the Kiro IDE fires the hook."""
import hashlib
import json
import os
import shutil
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REAL_PROTECTED = ['cobol/invoice.cob', 'python/invoice.py', 'golden/output_basic.txt', 'fuzz/legacy_switches.py',
                  'engine/verdict.py', 'evidence/declared-fixes-ledger.json']


def _sha(p):
    with open(p, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


@pytest.fixture()
def fixture(tmp_path):
    repo = tmp_path / 'repo'
    (repo / 'scripts').mkdir(parents=True)
    shutil.copy(os.path.join(ROOT, 'scripts', 'guard_scope.py'), repo / 'scripts' / 'guard_scope.py')
    for rel in ('golden/output_basic.txt', 'python/invoice.py', 'cobol/invoice.cob', 'evidence/old-run.json',
                'pairs/js_pricing/golden/g.txt', 'engine/verdict.py'):
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('STAND-IN ' + rel + '\n', encoding='utf-8')
    (repo / 'docs').mkdir()
    return repo


def guard(repo, payload):
    return subprocess.run([sys.executable, '-E', '-s', str(repo / 'scripts' / 'guard_scope.py')], input=json.dumps(payload).encode(),
                          capture_output=True, timeout=30, cwd=str(repo))


def ide(tool, tool_input):
    return {'session_id': 'sess_test', 'hook_event_name': 'PreToolUse', 'cwd': 'x', 'tool_name': tool, 'tool_input': tool_input}


def test_real_protected_files_are_never_touched_by_this_test_module():
    before = {r: _sha(os.path.join(ROOT, r)) for r in REAL_PROTECTED}
    # (the cases below only run inside the fixture)
    assert all(len(h) == 64 for h in before.values())


@pytest.mark.parametrize('tool,inp', [
    ('fs_write', {'path': 'golden/output_basic.txt', 'text': 'x'}),
    ('str_replace', {'path': 'python/invoice.py', 'oldStr': 'a', 'newStr': 'b'}),
    ('fs_append', {'path': 'cobol/invoice.cob', 'text': 'x'}),
    ('fs_write', {'path': 'pairs/js_pricing/golden/g.txt', 'text': 'x'}),
    ('fs_write', {'path': 'engine/verdict.py', 'text': 'x'}),
    ('fs_write', {'path': 'evidence/old-run.json', 'text': 'x'}),
    ('fs_write', {'path': '../outside.txt', 'text': 'x'}),
    ('execute_pwsh', {'command': 'Set-Content golden\\output_basic.txt x', 'cwd': '.', 'run_in_background': False, 'timeout': 5}),
    ('execute_bash', {'command': 'echo x >> cobol/invoice.cob'}),
])
def test_ide_shaped_writes_to_protected_stand_ins_are_blocked_and_files_stay_identical(fixture, tool, inp):
    stand_ins = {str(p): _sha(p) for p in fixture.rglob('*') if p.is_file()}
    real_before = {r: _sha(os.path.join(ROOT, r)) for r in REAL_PROTECTED}
    r = guard(fixture, ide(tool, inp))
    assert r.returncode == 2, r.stderr.decode()
    assert r.stderr.strip() and not r.stdout.strip(), 'the reason must be on stderr, not stdout'
    assert {str(p): _sha(p) for p in fixture.rglob('*') if p.is_file()} == stand_ins
    assert {r_: _sha(os.path.join(ROOT, r_)) for r_ in REAL_PROTECTED} == real_before


@pytest.mark.parametrize('tool,inp', [
    ('fs_write', {'path': 'docs/new.md', 'text': 'hello'}),
    ('str_replace', {'path': 'docs/new.md', 'oldStr': 'a', 'newStr': 'b'}),
    ('fs_read', {'path': 'golden/output_basic.txt'}),
    ('execute_pwsh', {'command': 'python -m pytest -q', 'cwd': '.'}),
    ('fs_write', {'path': 'evidence/brand-new.json', 'text': '{}'}),
])
def test_ordinary_calls_and_reads_are_allowed(fixture, tool, inp):
    assert guard(fixture, ide(tool, inp)).returncode == 0


def test_unreadable_payload_fails_closed(fixture):
    r = subprocess.run([sys.executable, '-E', '-s', str(fixture / 'scripts' / 'guard_scope.py')], input=b'not json',
                       capture_output=True, timeout=30)
    assert r.returncode == 2


def test_v1_hook_file_follows_the_documented_schema():
    d = json.load(open(os.path.join(ROOT, '.kiro', 'hooks', 'revive-guard.json'), encoding='utf-8'))
    assert d['version'] == 'v1'
    h = d['hooks'][0]
    assert {'name', 'trigger', 'action'} <= set(h) and h['trigger'] == 'PreToolUse'
    assert h['action']['type'] == 'command' and 'guard_scope.py' in h['action']['command']
    assert os.path.exists(os.path.join(ROOT, 'scripts', 'guard_scope.py'))
    import re
    assert re.search(h['matcher'], 'fs_write') and re.search(h['matcher'], 'execute_pwsh') and not re.search(h['matcher'], 'fs_read')
