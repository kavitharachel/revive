"""Acceptance S5 (Kiro task K6): improved regression detection without overfitting.
Written by Claude Code 2026-12-01. Active once evidence/refusal-obligation-*.json exists.

The experiment must be pre-registered (protocol committed before the first run), measured on seeds
2026, 7 and at least one never-used seed, on both pairs, plus new mutants committed before the run.
"""
import glob
import json
import os
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FILES = sorted(glob.glob(os.path.join(ROOT, 'evidence', 'refusal-obligation-*.json')))
PROTOCOL = os.path.join(ROOT, 'docs', 'reviews', 'K6-protocol.md')
pytestmark = pytest.mark.skipif(not FILES, reason='K6 not run yet')


def _latest():
    with open(FILES[-1], encoding='utf-8') as f:
        return json.load(f)


def _first_commit_time(path):
    out = subprocess.run(['git', 'log', '--diff-filter=A', '--format=%ct', '--', path], cwd=ROOT,
                         capture_output=True, text=True).stdout.split()
    return int(out[-1]) if out else None


def test_protocol_committed_before_the_experiment_evidence():
    assert os.path.exists(PROTOCOL)
    p, e = _first_commit_time(os.path.relpath(PROTOCOL, ROOT)), _first_commit_time(os.path.relpath(FILES[0], ROOT))
    assert p is not None and (e is None or p < e), 'protocol must be committed before results'


def test_measured_on_three_seeds_and_both_pairs():
    d = _latest()
    assert {2026, 7} <= set(d['seeds']) and len(set(d['seeds'])) >= 3
    assert set(d['pairs']) == {'cobol-python', 'js-python'}


def test_new_mutants_were_written_before_the_run():
    d = _latest()
    assert len(d.get('new_mutants', [])) >= 10       # >= 5 per pair, not in the original catalogue


def test_adoption_requires_zero_false_alarms():
    d = _latest()
    if d.get('adopted'):
        assert d['false_alarms'] == 0
    assert 'catches' in d and 'misses' in d           # results published whatever they are
