"""
Contract checks: Python-only rules from docs/CHANGES-phaseA.md where the port
deliberately does NOT copy COBOL (D2 resync, D7/D8 refusal of non-PIC-9 input).

These are a separate kill source from the COBOL oracle and are reported
separately, so the oracle-only mutation score is never inflated by them.
Each check returns None on pass or a short failure reason.
"""
from __future__ import annotations

from fuzz.generator import H, I

D2_RECS = [H(3, 'FIRST', 3, 0, 0), I('A', 1, 100), H(4, 'SECOND', 1, 0, 0),
           I('B', 1, 200), I('C', 1, 300)]


def _refuses(mod, records) -> str | None:
    try:
        mod.process(list(records))
    except ValueError:
        return None
    return 'input accepted, expected RecordFormatError'


def c_d2_resync(mod):
    try:
        out = mod.process(list(D2_RECS))
    except Exception as e:  # noqa: BLE001
        return f'crash {type(e).__name__}'
    if '  Invoice: 000004  Customer: SECOND' not in out:
        return 'second invoice lost'
    if '  GRAND TOTAL (   2 invoices):       3.00' not in out:
        return 'grand total line differs'
    return None


def c_d8_refuse_negative_price(mod):
    return _refuses(mod, [H(1, 'ACME', 1, 0, 0), ('I' + 'REFUND'.ljust(20) + '0016' + '    -500').ljust(80)])


def c_d8_refuse_plus_sign(mod):
    return _refuses(mod, [H(1, 'ACME', 1, 0, 0), ('I' + 'X'.ljust(20) + '0001' + '+0000500').ljust(80)])


def c_d7_refuse_embedded_space(mod):
    rec = H(1, 'ACME', 1, 0, 0)
    return _refuses(mod, [rec[:43] + '1 2 ' + rec[47:], I('A', 1, 100)])


CONTRACTS = [c_d2_resync, c_d8_refuse_negative_price, c_d8_refuse_plus_sign, c_d7_refuse_embedded_space]


def run_contracts(mod) -> list[dict]:
    """Return the failed contracts (empty list = all pass)."""
    failed = []
    for c in CONTRACTS:
        why = c(mod)
        if why:
            failed.append({'contract': c.__name__, 'reason': why})
    return failed
