"""
Migration-pair registry and the adapter contract (spec: .kiro/specs/universal-engine/design.md).

A pair supplies everything language-specific; the engine (discover, replay, verdict, challenge,
shadow worker, ledger validation, minimisation) is shared and never imports a pair directly.

Only pairs listed here exist. Ports are addressed by catalogue id; no code from a request is
ever executed.
"""
from __future__ import annotations

import importlib

REGISTRY = {
    'cobol-python': 'pairs.cobol_invoice',
    'js-python': 'pairs.js_pricing.adapter',
}
_LOADED: dict = {}


class Pair:
    """Adapter contract. Attributes/methods every pair provides:

    id, title, source_lang, target_lang, source_file, port_file (repo-relative paths for display)
    switches            engine.switchset.SwitchSet of legacy behaviours (patches on the port source)
    ledger()            {'ledger', 'by_rule', 'by_switch'} - validated with engine.ledger.validate
    mutants             [{'id', 'name', 'family', 'patches', 'equivalent': bool}]
    valid_port(p) / port_source(p) / fix_base(p) / origin_source()
    oracle()            context manager: .run(records) -> {'lines', 'error', 'partial_lines'?}, .runs
    run_port(port)      -> callable records -> {'lines', 'error'}  (the ONLY thing discovery gets)
    schedule(seed, **plan) -> iterator of (strategy, index, records, why)
    golden(scenario)    -> expected legacy output lines for a golden scenario
    rules_of(records, port_lines) -> sorted rule ids triggered (prioritisation only)
    classify(src, port) -> {'verdict', 'categories', 'diffs'}  ('MATCH' when identical)
    simplifiers         [fn(records, failing, budget) -> records] after ddmin
    build_case_file(records, port, label) -> case file dict with 'verdict', 'verdict_reason', ...
    default_plan        dict of schedule budgets
    """
    id = title = source_lang = target_lang = source_file = port_file = ''


def get_pair(pair_id: str) -> Pair:
    if pair_id not in REGISTRY:
        raise ValueError(f'unknown migration pair {pair_id!r}')
    if pair_id not in _LOADED:
        _LOADED[pair_id] = importlib.import_module(REGISTRY[pair_id]).PAIR
    return _LOADED[pair_id]


def pair_ids() -> list[str]:
    return list(REGISTRY)
