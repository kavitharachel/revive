"""
Regression test for B1: the UI showed a stale mutation score on a fresh clone.

A git clone gives every file the same mtime, so mtime-based "latest" picked the
Phase-2 file (82.4 %, old invoice.py) instead of the Phase-A run (100 %).
These tests copy the real evidence files into a temp folder, force hostile
mtimes, and check the selection is driven by file content only.
Nothing in evidence/ is modified.
"""
from __future__ import annotations

import glob
import os
import re
import shutil
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)

import server  # noqa: E402
from fuzz.evidence_select import file_sha256, load_json, recorded_py_sha, select  # noqa: E402

EV = os.path.join(ROOT, 'evidence')
CUR_SHA = file_sha256(os.path.join(ROOT, 'python', 'invoice.py'))
STALE = 'mutations-s2026-v300-a300.json'          # Phase 2, old invoice.py, 82.4 %
GOOD = 'mutations-s2026-v300-a300-phaseA-r3.json'  # Phase A, current invoice.py, 100 %


@pytest.fixture
def ev_copy(tmp_path):
    names = [os.path.basename(p) for p in glob.glob(os.path.join(EV, 'mutations-*.json'))
             + glob.glob(os.path.join(EV, 'fuzz-*-n1000-*.json'))]
    for n in names:
        shutil.copy2(os.path.join(EV, n), tmp_path / n)
    return tmp_path


def _completed(d):
    return d.get('stop_reason') == 'completed'


@pytest.mark.parametrize('stale_mtime', ['same', 'newest'])
def test_mutation_selection_ignores_mtime(ev_copy, stale_mtime):
    files = sorted(glob.glob(str(ev_copy / 'mutations-*.json')))
    for p in files:                       # fresh clone: identical mtimes
        os.utime(p, (1_000_000_000, 1_000_000_000))
    if stale_mtime == 'newest':           # worst case: stale file looks newest
        os.utime(ev_copy / STALE, (2_000_000_000, 2_000_000_000))
    path, d = select(files, CUR_SHA, _completed)
    assert os.path.basename(path) == GOOD
    assert d['mutation_score']['percent'] == 100.0
    assert d['mutation_score']['oracle_only']['percent'] == 89.5


def test_incomplete_runs_are_never_selected(ev_copy):
    files = glob.glob(str(ev_copy / 'mutations-*.json'))
    path, d = select(files, CUR_SHA, _completed)
    assert d['stop_reason'] == 'completed'
    assert 'phaseA.json' not in path and 'phaseA-r2.json' not in path


def test_old_invoice_hash_loses_even_with_higher_revision(tmp_path):
    a = tmp_path / 'x-r9.json'
    b = tmp_path / 'x.json'
    a.write_text('{"invoice_py_sha256": "00"}', encoding='utf-8')
    b.write_text('{"invoice_py_sha256": "%s"}' % CUR_SHA.upper(), encoding='utf-8')
    assert select([str(a), str(b)], CUR_SHA)[0] == str(b)


def test_unreadable_file_is_skipped(tmp_path):
    bad = tmp_path / 'x-r5.json'
    bad.write_text('{not json', encoding='utf-8')
    good = tmp_path / 'x.json'
    good.write_text('{}', encoding='utf-8')
    assert select([str(bad), str(good)], CUR_SHA)[0] == str(good)


def test_server_evidence_summary_on_fresh_clone(ev_copy, monkeypatch):
    for p in glob.glob(str(ev_copy / '*.json')):
        os.utime(p, (1_000_000_000, 1_000_000_000))
    os.utime(ev_copy / STALE, (2_000_000_000, 2_000_000_000))
    monkeypatch.setattr(server, 'EVIDENCE_DIR', str(ev_copy))
    s = server.evidence_summary()
    assert s['mutations']['file'].endswith(GOOD)
    assert s['mutations']['mutation_score']['percent'] == 100.0
    # Expected: among fuzz files recorded with the CURRENT invoice.py, the highest -rN revision.
    # (Computed from the files, so new reruns do not break the test.)
    for key, pat in (('fuzz_valid', 'fuzz-valid-s*-n1000-*.json'), ('fuzz_adversarial', 'fuzz-adversarial-s*-n1000-*.json')):
        cur = []
        for p in glob.glob(str(ev_copy / pat)):
            d = load_json(p) or {}
            if (recorded_py_sha(d) or '') == CUR_SHA:
                m = re.search(r'-r(\d+)\.json$', p)
                cur.append((int(m.group(1)) if m else 1, os.path.basename(p)))
        assert cur, key
        assert s[key]['file'].endswith(max(cur)[1]), (key, s[key]['file'])
        assert s[key]['invoice_py_sha256'].lower() == CUR_SHA


def test_no_mtime_ordering_left_in_selectors():
    for rel in ('server.py', os.path.join('scripts', 'build_report.py')):
        with open(os.path.join(ROOT, rel), encoding='utf-8') as f:
            assert 'getmtime' not in f.read(), rel
