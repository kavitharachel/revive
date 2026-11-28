"""
Declared-fixes ledger (spec: .kiro/specs/blind-defect-challenge/ requirement 1).

`evidence/declared-fixes-ledger.json` lists, before any test runs, every way the port is
authorised to differ from COBOL. load() validates it against the discrepancy rules
(fuzz/explain.py) and the legacy switches (fuzz/legacy_switches.py) and refuses an
inconsistent ledger.
"""
from __future__ import annotations

import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
LEDGER_PATH = os.path.join(ROOT, 'evidence', 'declared-fixes-ledger.json')
DECISIONS = ('PRESERVE_LEGACY', 'DO_NOT_COPY', 'REFUSE_INPUT', 'NO_ORACLE')


class LedgerError(ValueError):
    pass


def validate(ledger: dict) -> dict:
    from fuzz.explain import RULES
    from fuzz.legacy_switches import SWITCHES
    entries = ledger.get('entries')
    if not isinstance(entries, list) or not entries:
        raise LedgerError('ledger has no entries')
    by_rule = {}
    for e in entries:
        r = e.get('rule')
        if r in by_rule:
            raise LedgerError(f'duplicate rule {r}')
        if r not in RULES:
            raise LedgerError(f'rule {r} is not in fuzz/explain.py RULES')
        if e.get('decision') not in DECISIONS:
            raise LedgerError(f'rule {r}: unknown decision {e.get("decision")!r}')
        sw = e.get('switch')
        if sw is not None and sw not in SWITCHES:
            raise LedgerError(f'rule {r}: unknown switch {sw!r}')
        if e['decision'] in ('DO_NOT_COPY', 'REFUSE_INPUT') and sw is None:
            raise LedgerError(f'rule {r}: a correction needs the switch that re-creates the COBOL behaviour')
        if e['decision'] in ('PRESERVE_LEGACY', 'NO_ORACLE') and sw is not None:
            raise LedgerError(f'rule {r}: {e["decision"]} must not name a switch')
        if sw is not None and r not in SWITCHES[sw].get('rules', []):
            raise LedgerError(f'rule {r}: switch {sw} does not cover it')
        by_rule[r] = e
    missing = set(RULES) - set(by_rule)
    if missing:
        raise LedgerError(f'rules without a decision: {sorted(missing)}')
    unused = set(SWITCHES) - {e['switch'] for e in entries if e.get('switch')}
    if unused:
        raise LedgerError(f'switches not declared by any rule: {sorted(unused)}')
    for sw, spec in SWITCHES.items():
        for r in spec.get('rules', []):
            if r in by_rule and by_rule[r].get('switch') != sw:
                raise LedgerError(f'switch {sw} says it covers {r}, but the ledger maps {r} to '
                                  f'{by_rule[r].get("switch")}')
    return by_rule


def load(path: str = LEDGER_PATH) -> dict:
    """-> {'ledger': raw dict, 'by_rule': {rule: entry}, 'by_switch': {switch: [rules]}}."""
    with open(path, encoding='utf-8') as f:
        ledger = json.load(f)
    by_rule = validate(ledger)
    by_switch: dict[str, list[str]] = {}
    for r, e in by_rule.items():
        if e.get('switch'):
            by_switch.setdefault(e['switch'], []).append(r)
    return {'ledger': ledger, 'by_rule': by_rule, 'by_switch': by_switch}


def corrections() -> list[str]:
    """Switch ids of every declared correction (each can be left out to build a FIX- release)."""
    return sorted(load()['by_switch'])
