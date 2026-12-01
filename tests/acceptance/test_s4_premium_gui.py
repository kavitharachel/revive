"""Acceptance S4 (Kiro task K7c): premium GUI. Written by Claude Code 2026-12-01.

Active once ui/seance.html declares data-layout="command-center" on <body>. Static checks only;
the browser checks (360 px overflow, keyboard path) are in docs/KIRO-MASTER-PROMPT.md stage S4.
"""
import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
UI = open(os.path.join(ROOT, 'ui', 'seance.html'), encoding='utf-8').read()
pytestmark = pytest.mark.skipif('data-layout="command-center"' not in UI, reason='K7c not implemented yet')

TOKENS = {'#020408', '#070B14', '#14B8A6', '#D4AF37', '#F43F5E'}


def test_identity_tokens_present():
    for t in TOKENS:
        assert t.lower() in UI.lower(), t


def test_persistent_regions_exist_with_accessible_roles():
    assert re.search(r'id="release-decision"[^>]*aria-live="polite"|aria-live="polite"[^>]*id="release-decision"', UI)
    assert re.search(r'<aside[^>]*id="copilot"', UI)
    assert 'id="court"' in UI and 'id="activity"' in UI and 'id="impact"' in UI


def test_every_verdict_has_icon_and_text_label():
    for label in ('FAITHFUL', 'APPROVED', 'PORT DEFECT', 'HELD'):
        assert label in UI, label
    for icon in ('✓', '◆', '✕', '?'):
        assert icon in UI


def test_copilot_modes_are_labelled_honestly():
    assert 'no AI' in UI or 'No AI' in UI           # deterministic evidence Q&A mode
    assert 'K1' in UI or 'Kiro session' in UI        # replayed Kiro transcript mode, never "live AI"


def test_responsive_breakpoints_and_reduced_motion():
    assert re.search(r'@media\s*\(max-width:\s*7\d\dpx\)', UI)
    assert 'prefers-reduced-motion' in UI
