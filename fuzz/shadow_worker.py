"""
Isolated runner for the port and its legacy shadows.

Spec: .kiro/specs/counterfactual-replay/ (requirements 2.1-2.3).

Run only through run_variants() below, which starts the shared isolated worker
    python -I engine/shadow_worker.py   (pair cobol-python)
(isolated mode: no PYTHONPATH, no user site, script dir not trusted for
imports) with a timeout. The worker:
  * accepts only a port id (canonical or a catalogue mutant id) and switch ids
    from fuzz/legacy_switches.SWITCHES - never code;
  * reads python/invoice.py, applies the mutant and switches in memory;
  * runs process(records) in a fresh module; writes no files.
"""
from __future__ import annotations

import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
INVOICE_PY = os.path.join(ROOT, 'python', 'invoice.py')
WORKER_TIMEOUT_SEC = 60


FIX_PREFIX = 'FIX-'


def refusal_switches() -> frozenset:
    """Switches re-creating a REFUSE_INPUT behaviour (D7/D8): never built into an approved release."""
    from engine.challenge import refusal_switches as _rs
    from fuzz.ledger import load
    return _rs(load())


def fix_base_switches(port: str) -> tuple[str, ...]:
    """A `FIX-<SWITCH>` release copies every COBOL behaviour EXCEPT <SWITCH> and keeps the declared
    refusal of malformed numbers (engine/challenge.py fix_base; measured reason in its history:
    NUMVAL_LENIENT printed invoice 000000 where COBOL prints 000124 for '  12A4')."""
    from engine.challenge import fix_base
    from fuzz.legacy_switches import SWITCHES
    from fuzz.ledger import load
    from engine.switchset import SwitchSet
    return fix_base(SwitchSet(SWITCHES), load(), port)


def port_source(port: str) -> str:
    """Canonical invoice.py source, a catalogue mutant of it, or a FIX- release (ids only)."""
    with open(INVOICE_PY, encoding='utf-8') as f:
        src = f.read()
    if port == 'canonical':
        return src
    if isinstance(port, str) and port.startswith(FIX_PREFIX):
        from fuzz.legacy_switches import build_shadow
        out, err = build_shadow(src, fix_base_switches(port))
        if out is None:
            raise ValueError(f'release {port} invalid: {err}')
        return out
    from mutations.catalog import MUTANTS, apply
    m = next((m for m in MUTANTS if m['id'] == port), None)
    if m is None:
        raise ValueError(f'unknown port {port!r}')
    out, err = apply(src, m)
    if out is None:
        raise ValueError(f'mutant {port} invalid: {err}')
    return out


def valid_port(port) -> bool:
    if port == 'canonical':
        return True
    if isinstance(port, str) and port.startswith(FIX_PREFIX):
        from fuzz.legacy_switches import ORDER
        return port[len(FIX_PREFIX):] in ORDER
    from mutations.catalog import MUTANTS
    return isinstance(port, str) and any(m['id'] == port for m in MUTANTS)


def run_variants(jobs: list[dict], port: str = 'canonical', timeout: int = WORKER_TIMEOUT_SEC) -> dict:
    """Run jobs in a fresh isolated process: the shared engine worker (engine/shadow_worker.py)
    with the COBOL -> Python pair. Never raises on worker failure."""
    from engine.shadow_worker import run_variants as _run
    return _run('cobol-python', jobs, port=port, timeout=timeout)
