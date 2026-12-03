"""Acceptance S3: Kiro hooks guard (K2) and Migration Court (K3). Written by Claude Code 2026-12-01.

Court interface required by these tests (from .kiro/specs/copilot-court-repair/design.md §3):
  engine.court.ruling_from_verdict(engine_verdict: str) -> str
  engine.court.try_case(case: dict, pair_id: str) -> dict   # case = one recorded challenge case
  engine.court.release_ruling(rulings: list[str]) -> str
  engine.court.REFUSAL_OBLIGATION: bool                    # False until the R2.6 gate passes
"""
import json
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
RESULTS = {'cobol-python': 'evidence/challenge-results-20261129T014856Z.json',
           'js-python': 'evidence/challenge-results-js-python-20261128T133102Z.json'}
MAP = {'PORT_DEFECT': 'REGRESSION', 'APPROVED_DIVERGENCE': 'APPROVED_CORRECTION', 'UNRESOLVED': 'UNRESOLVED'}

# ── K2: guard hook ────────────────────────────────────────────────────────────
GUARD = os.path.join(ROOT, 'scripts', 'guard_scope.py')
SAMPLE = os.path.join(ROOT, 'docs', 'reviews', 'K2-payload-sample.json')
guard_ready = pytest.mark.skipif(not (os.path.exists(GUARD) and os.path.exists(SAMPLE)),
                                 reason='K2 not implemented yet (guard or captured payload missing)')


def _payload_with_path(path):
    """The real captured KAS payload with every path-like string value replaced by `path`."""
    with open(SAMPLE, encoding='utf-8') as f:
        d = json.load(f)

    def walk(x):
        if isinstance(x, dict):
            return {k: walk(v) for k, v in x.items()}
        if isinstance(x, list):
            return [walk(v) for v in x]
        if isinstance(x, str) and ('/' in x or '\\' in x or x.endswith(('.py', '.txt', '.json', '.md'))):
            return path
        return x
    return json.dumps(walk(d))


def _guard(stdin):
    return subprocess.run([sys.executable, GUARD], input=stdin, text=True, capture_output=True, cwd=ROOT,
                          timeout=10).returncode


@guard_ready
@pytest.mark.parametrize('path', ['golden/output_basic.txt', 'cobol/invoice.cob', 'evidence/casefiles/x.json',
                                  'pairs/js_pricing/ledger.json', 'engine/verdict.py', '../outside.txt'])
def test_guard_blocks_protected_and_outside_paths(path):
    assert _guard(_payload_with_path(path)) == 2


@guard_ready
@pytest.mark.parametrize('path', ['server.py', 'ui/seance.html', 'docs/reviews/note.md'])
def test_guard_allows_ordinary_paths(path):
    assert _guard(_payload_with_path(path)) == 0


@guard_ready
@pytest.mark.parametrize('stdin', ['', 'not json', '{"unexpected": true}'])
def test_guard_fails_closed(stdin):
    assert _guard(stdin) == 2


def _hook_registrations():
    """Every hook registration in .kiro/hooks, in the two formats Kiro reads (widened 2026-12-03 with owner approval;
    the original test read *.json only, but the verify hook that fired natively is a *.kiro.hook file):
      *.json       v1 file {"version", "hooks": [{"name", "trigger", "matcher", "action": {"type", "command"}}]}
      *.kiro.hook  IDE file, one hook: {"enabled", "name", "when": {"type", ...}, "then": {"type", "command"|"prompt"}}"""
    hooks = os.path.join(ROOT, '.kiro', 'hooks')
    regs = []
    for f in sorted(os.listdir(hooks)):
        p = os.path.join(hooks, f)
        if f.endswith('.kiro.hook'):
            with open(p, encoding='utf-8') as fh:
                d = json.load(fh)
            assert isinstance(d.get('when'), dict) and isinstance(d.get('then'), dict), f
            regs.append({'file': f, 'enabled': d.get('enabled', True) is True, 'event': d['when'].get('type'),
                         'tool_types': d['when'].get('toolTypes') or [], 'patterns': d['when'].get('patterns') or [],
                         'matcher': None, 'action': d['then'].get('type'),
                         'text': d['then'].get('command') or d['then'].get('prompt') or ''})
        elif f.endswith('.json'):
            with open(p, encoding='utf-8') as fh:
                d = json.load(fh)
            assert isinstance(d.get('hooks'), list) and d['hooks'], f
            for h in d['hooks']:
                assert isinstance(h.get('action'), dict), (f, h.get('name'))
                regs.append({'file': f, 'enabled': h.get('enabled', True) is True, 'event': h.get('trigger'),
                             'tool_types': [], 'patterns': [], 'matcher': h.get('matcher'),
                             'action': h['action'].get('type'), 'text': h['action'].get('command') or ''})
    return regs


@guard_ready
def test_kiro_hooks_are_registered_and_evidence_exists():
    import fnmatch
    import re
    regs = _hook_registrations()
    text = ''.join(r['text'] for r in regs)
    assert 'guard_scope.py' in text and 'hook_verify.py' in text

    # the guard: enabled, runs before a tool, as a command that runs scripts/guard_scope.py, and covers write tools
    guard = [r for r in regs if r['enabled'] and 'guard_scope.py' in r['text']]
    assert guard, 'no enabled registration runs scripts/guard_scope.py'
    for r in guard:
        assert r['event'] in ('preToolUse', 'PreToolUse'), r
        assert r['action'] in ('runCommand', 'command'), r
        assert re.search(r'\bpython3?\b.*scripts[\\/]guard_scope\.py', r['text']), r
        if r['matcher'] is not None:
            assert all(re.search(r['matcher'], t) for t in ('fs_write', 'str_replace')), r
        else:
            assert 'write' in r['tool_types'], r
    assert os.path.isfile(GUARD)

    # the re-verification hook: enabled, on file edits of the port and the server, runs scripts/hook_verify.py
    verify = [r for r in regs if r['enabled'] and 'hook_verify.py' in r['text']]
    assert verify, 'no enabled registration runs scripts/hook_verify.py'
    for r in verify:
        assert r['event'] in ('fileEdited', 'PostFileSave'), r
        assert r['action'] in ('askAgent', 'runCommand', 'command'), r
        assert re.search(r'\bpython3?\b.*scripts[\\/]hook_verify\.py', r['text']), r
        for target in ('python/invoice.py', 'server.py'):
            assert any(fnmatch.fnmatch(target, pat) for pat in r['patterns']), (r['file'], target)
    assert os.path.isfile(os.path.join(ROOT, 'scripts', 'hook_verify.py'))

    runs = os.path.join(ROOT, 'evidence', 'hook-runs')
    assert any(f.endswith('-kiro-hook.json') for f in os.listdir(runs)), 'no Kiro-triggered hook run recorded'


# ── K3: Migration Court ───────────────────────────────────────────────────────
court_ready = pytest.mark.skipif(not os.path.exists(os.path.join(ROOT, 'engine', 'court.py')),
                                 reason='K3 not implemented yet (engine/court.py missing)')


def _cases():
    for pid, path in RESULTS.items():
        with open(os.path.join(ROOT, path), encoding='utf-8') as f:
            for card in json.load(f)['cards']:
                for case in card['cases']:
                    yield pid, card, case


@court_ready
def test_rulings_equal_recorded_verdicts_on_every_recorded_case():
    from engine import court
    n = 0
    for pid, card, case in _cases():
        rec = court.try_case(case, pid)
        assert rec['ruling'] == MAP[case['verdict']], (pid, card['port'], case['verdict'], rec['ruling'])
        assert rec.get('engine_verdict') == case['verdict']
        n += 1
    assert n == 86          # all recorded cases of both runs (54 approved, 27 defect, 5 unresolved)


@court_ready
def test_court_record_contract_and_determinism():
    from engine import court
    pid, _, case = next(_cases())
    a, b = court.try_case(case, pid), court.try_case(case, pid)
    assert a == b
    for k in ('schema', 'pair', 'counterexample', 'money_deltas', 'rules_triggered', 'prosecution', 'defence',
              'ruling', 'standard', 'engine_verdict'):
        assert k in a, k
    assert a['schema'] == 'revive.court/1'


@court_ready
@pytest.mark.parametrize('rulings,expected', [
    (['APPROVED_CORRECTION', 'REGRESSION'], 'BLOCK'),
    (['UNRESOLVED', 'APPROVED_CORRECTION'], 'HOLD'),
    (['APPROVED_CORRECTION'], 'APPROVE'),
    ([], 'CLEAR'),
])
def test_release_ruling_table(rulings, expected):
    from engine import court
    assert court.release_ruling(rulings) == expected


@court_ready
def test_refusal_obligation_stays_off_without_published_gate_evidence():
    from engine import court
    if court.REFUSAL_OBLIGATION:
        import glob
        files = glob.glob(os.path.join(ROOT, 'evidence', 'refusal-obligation-*.json'))
        assert files, 'R2.6 enabled without gate evidence'
        d = json.load(open(sorted(files)[-1], encoding='utf-8'))
        assert set(d['seeds']) >= {2026, 7} and len(d['seeds']) >= 3
        assert d['false_alarms'] == 0
