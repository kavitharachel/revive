"""scripts/guard_scope.py: blocks protected writes with exit code 2, fails closed. Real-payload format: unverified."""
import json
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import guard_scope  # noqa: E402


def run(payload_text):
    return subprocess.run([sys.executable, '-E', '-s', os.path.join(ROOT, 'scripts', 'guard_scope.py')],
                          input=payload_text.encode(), capture_output=True, timeout=30)


@pytest.mark.parametrize('path', ['golden/output_basic.txt', 'cobol/invoice.cob', 'python/invoice.py',
                                  'pairs/js_pricing/golden/x.txt', 'pairs/js_pricing/legacy/pricing.js',
                                  'evidence/casefiles/x.json', 'engine/verdict.py', 'fuzz/legacy_switches.py',
                                  'evidence/declared-fixes-ledger.json', '../other/file.txt',
                                  'C:\\Windows\\system.ini'])
def test_protected_and_outside_paths_are_blocked(path):
    p = run(json.dumps({'toolName': 'fsWrite', 'toolInput': {'path': path, 'text': 'x'}}))
    assert p.returncode == 2, (path, p.stderr)


def test_absolute_path_inside_repo_is_normalised_and_blocked():
    p = run(json.dumps({'tool': 'write', 'input': {'file_path': os.path.join(ROOT, 'golden', 'output_basic.txt')}}))
    assert p.returncode == 2


def test_existing_evidence_is_blocked_new_evidence_is_allowed():
    existing = next(f for f in os.listdir(os.path.join(ROOT, 'evidence')) if f.endswith('.json'))
    assert run(json.dumps({'tool': 'write', 'path': 'evidence/' + existing})).returncode == 2
    assert run(json.dumps({'tool': 'write', 'path': 'evidence/brand-new-file-xyz.json'})).returncode == 0


@pytest.mark.parametrize('path', ['revive_mcp/tools.py', 'ui/seance.html', 'tests/test_x.py', 'docs/a.md'])
def test_ordinary_files_are_allowed(path):
    assert run(json.dumps({'tool': 'fsWrite', 'path': path})).returncode == 0


def test_shell_command_touching_protected_path_is_blocked():
    assert run(json.dumps({'tool': 'shell', 'command': 'echo x >> golden/output_basic.txt'})).returncode == 2
    assert run(json.dumps({'tool': 'shell', 'command': 'python -m pytest -q'})).returncode == 0


@pytest.mark.parametrize('text', ['', 'not json', '42', 'null', '{"tool": "write"}'])
def test_fails_closed_on_unreadable_or_targetless_payloads(text):
    assert run(text).returncode == 2
