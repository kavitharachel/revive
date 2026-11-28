"""
Blind Defect Challenge (spec: .kiro/specs/blind-defect-challenge/ requirements 4 and 5).

This module KNOWS the answer (the card table); fuzz/discover.py does not. run_card() builds an
opaque `run_port` function for the card's port, hands only that to discover(), sends each
minimised discrepancy to the unchanged forensic case-file engine (fuzz/casefile.py), and
returns a sealed result plus a separate reveal.

Cards:
  * regression  - a catalogue mutant M1-M21 of python/invoice.py (an unintended change);
  * approved    - the canonical release (every declared correction), or a FIX-<SWITCH> release
                  that copies every COBOL behaviour except one declared correction.
Expected classes come from this table, never from the run.
"""
from __future__ import annotations

from engine import challenge as _engine
from fuzz.oracle import load_module, run_python
from fuzz.shadow_worker import FIX_PREFIX, port_source  # noqa: F401

EQUIVALENT = {'M16', 'M18'}   # catalogue: written equivalence proofs (mutations/catalog.py)
DEFAULT_PLAN = {'n_random': 30, 'n_boundary': 26, 'n_ties': 24, 'n_sweep': 72, 'n_struct': 40}
SEVERITY = _engine.SEVERITY


def _pair():
    from engine.pairs import get_pair
    return get_pair('cobol-python')


def card_table() -> list[dict]:
    return _engine.card_table(_pair())


def deal(seed: int | None = None) -> dict:
    """Shuffle cards behind sealed ids (new order per server start unless a seed is given)."""
    return _engine.deal(_pair(), seed)


def make_runner(port: str):
    """The opaque function handed to discovery: records -> {'lines', 'error'}. Nothing else."""
    mod = load_module(port_source(port), 'challenge_port')

    def run_port(records):
        return run_python(mod, records)
    return run_port


sealed_case = _engine.sealed_case
outcome = _engine.outcome


def run_card(card_id: str, card: dict, *, seed: int = 2026, on_event=None, should_stop=None,
             time_limit: float = 120.0, plan: dict | None = None) -> dict:
    return _engine.run_card(_pair(), card_id, card, seed=seed, on_event=on_event, should_stop=should_stop,
                            time_limit=time_limit, plan=plan or DEFAULT_PLAN)
