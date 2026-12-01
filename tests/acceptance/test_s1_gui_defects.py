"""Acceptance S1 (Kiro task K7a/K7b): visible GUI defects. Written by Claude Code 2026-12-01.

The xfail(strict=True) tests encode defects that exist TODAY. When Kiro fixes a defect the test
passes, strict xfail turns that into a failure, and Kiro must delete the marker in the same commit
(so the fix is proven by a test that failed before it).
"""
import json
import os
import re
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
UI = os.path.join(ROOT, 'ui', 'seance.html')


def _ui():
    with open(UI, encoding='utf-8') as f:
        return f.read()


def _ledger_keys(path):
    with open(os.path.join(ROOT, path), encoding='utf-8') as f:
        d = json.load(f)
    entries = d.get('entries') or d.get('rules')
    keys = set()
    for e in entries:
        keys |= set(e)
    return keys


def _contrast(a, b):
    def lum(h):
        h = h.lstrip('#')
        v = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
    x, y = lum(a), lum(b)
    return (max(x, y) + 0.05) / (min(x, y) + 0.05)


def _token(css, name):
    m = re.search(r'--' + re.escape(name) + r'\s*:\s*(#[0-9a-fA-F]{6})', css)
    assert m, f'token --{name} not found'
    return m.group(1)


@pytest.mark.xfail(strict=True, reason='G1: JS reveal prints "undefined" (cobol_behaviour vs legacy_behaviour) — fix in K7a')
def test_g1_every_ledger_field_the_reveal_reads_exists_for_both_pairs():
    """Every `e.<field>` read by the reveal ledger template exists in BOTH ledgers, or is read with a
    `??` fallback whose alternative exists in the other ledger."""
    ui = _ui()
    m = re.search(r'v\.ledger\.map\(e\s*=>(.*?)\)\.join', ui, re.S)
    assert m, 'reveal ledger template not found'
    tpl = m.group(1)
    cobol = _ledger_keys('evidence/declared-fixes-ledger.json')
    js = _ledger_keys('pairs/js_pricing/ledger.json')
    fallbacks = {(a, b) for a, b in re.findall(r'e\.(\w+)\s*\?\?\s*e\.(\w+)', tpl)}
    covered = {a for a, b in fallbacks} | {b for a, b in fallbacks}
    for field in set(re.findall(r'e\.(\w+)', tpl)):
        if field in covered:
            pair = next((a, b) for a, b in fallbacks if field in (a, b))
            assert any(p in cobol for p in pair) and any(p in js for p in pair), (field, pair)
        else:
            assert field in cobol and field in js, f'{field} missing from a ledger: renders "undefined"'


@pytest.mark.xfail(strict=True, reason='G3: muted text 3.90:1 on panels — raise to >= 4.5:1 in K7b')
def test_g3_muted_text_meets_wcag_aa_on_panels():
    ui = _ui()
    assert _contrast(_token(ui, 'muted'), _token(ui, 'panel')) >= 4.5
    assert _contrast(_token(ui, 'muted'), _token(ui, 'bg')) >= 4.5


def test_body_text_contrast_stays_aa():
    ui = _ui()
    assert _contrast(_token(ui, 'text'), _token(ui, 'panel')) >= 4.5


def test_no_existing_control_id_is_removed_since_the_stable_release():
    """GUI work may add or restyle, never remove a control the e2e check or users rely on."""
    old = subprocess.run(['git', 'show', 'stable-2026-12-01:ui/seance.html'], cwd=ROOT, capture_output=True)
    if old.returncode != 0:
        pytest.skip('tag stable-2026-12-01 not available in this clone')
    ids = lambda s: set(re.findall(r'\bid="([A-Za-z][\w-]*)"', s))
    missing = ids(old.stdout.decode('utf-8')) - ids(_ui())
    assert not missing, f'control ids removed: {sorted(missing)}'


def test_ui_never_claims_parity_and_keeps_mode_labels():
    ui = _ui()
    assert 'parity confirmed' not in ui.lower()
    for label in ('LIVE', 'REPLAY'):
        assert label in ui
