"""
Declared-fixes ledger (spec: .kiro/specs/blind-defect-challenge/ requirement 1).

`evidence/declared-fixes-ledger.json` lists, before any test runs, every way the port is
authorised to differ from COBOL. load() validates it against the discrepancy rules
(fuzz/explain.py) and the legacy switches (fuzz/legacy_switches.py) and refuses an
inconsistent ledger.
"""
from __future__ import annotations

import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
LEDGER_PATH = os.path.join(ROOT, 'evidence', 'declared-fixes-ledger.json')
from engine.ledger import DECISIONS  # noqa: E402,F401


from engine.ledger import LedgerError, load as _load, validate as _validate  # noqa: E402,F401


def validate(ledger: dict) -> dict:
    from fuzz.explain import RULES
    from fuzz.legacy_switches import SWITCHES
    return _validate(ledger, RULES, SWITCHES)


def load(path: str = LEDGER_PATH) -> dict:
    """-> {'ledger': raw dict, 'by_rule': {rule: entry}, 'by_switch': {switch: [rules]}}."""
    from fuzz.explain import RULES
    from fuzz.legacy_switches import SWITCHES
    return _load(path, RULES, SWITCHES)


def corrections() -> list[str]:
    """Switch ids of every declared correction (each can be left out to build a FIX- release)."""
    return sorted(load()['by_switch'])
