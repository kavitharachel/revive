"""
Mutation catalogue for python/invoice.py.

Each mutant is a list of (old, new) source patches. Every `old` string must
occur exactly once in invoice.py, otherwise the mutant is INVALID. Patches are
applied to an in-memory copy only.

`equivalent` holds a written argument when we EXPECT the mutant to be
semantically equivalent. The engine still executes it: if it is killed, the
equivalence claim is refuted and it is scored as KILLED.

M1-M5 keep the meaning of the original tests/test_mutation.py definitions.
"""
from __future__ import annotations

IMPORT_OLD = 'from decimal import Decimal, ROUND_HALF_UP, InvalidOperation'
IMPORT_NEW = 'from decimal import Decimal, ROUND_HALF_UP, ROUND_HALF_EVEN, ROUND_DOWN, InvalidOperation'

_ROUND = '    return value.quantize(CENT, rounding=ROUND_HALF_UP)'
_DISC = '    disc_amount   = _round(subtotal * disc_rate / Decimal(100))'
_OVER = '        if subtotal > Decimal("999999.99"):'

MUTANTS = [
    dict(id='M1', family='rounding', name='HALF_UP -> HALF_EVEN',
         patches=[(_ROUND, _ROUND.replace('ROUND_HALF_UP', 'ROUND_HALF_EVEN'))]),
    dict(id='M2', family='discount', name='Discount subtracted twice',
         patches=[('    disc_subtotal = _round(subtotal - disc_amount)',
                   '    disc_subtotal = _round(subtotal - disc_amount - disc_amount)')]),
    dict(id='M3', family='tax', name='Tax on gross subtotal (before discount)',
         patches=[('    tax_amount    = _round(disc_subtotal * tax_rate / Decimal(100))',
                   '    tax_amount    = _round(subtotal * tax_rate / Decimal(100))')]),
    dict(id='M4', family='total', name='Invoice total omits tax',
         patches=[('    inv_total     = disc_subtotal + tax_amount', '    inv_total     = disc_subtotal')]),
    dict(id='M5', family='scaling', name='Discount rate not divided by 100',
         patches=[(_DISC, '    disc_amount   = _round(subtotal * disc_rate)')]),
    dict(id='M6', family='rounding', name='HALF_UP -> ROUND_DOWN (truncate)',
         patches=[(_ROUND, _ROUND.replace('ROUND_HALF_UP', 'ROUND_DOWN'))]),
    dict(id='M7', family='overflow', name='PIC overflow guard removed',
         patches=[(_OVER, '        if False:')]),
    dict(id='M8', family='boundary', name='Overflow guard > changed to >=',
         patches=[(_OVER, '        if subtotal >= Decimal("999999.99"):')]),
    dict(id='M9', family='validation', name='Empty-customer validation removed',
         patches=[('        if not customer_trimmed:', '        if False:')]),
    dict(id='M10', family='validation', name='Zero-quantity validation removed',
         patches=[('    if qty == 0:', '    if False:')]),
    dict(id='M11', family='record-count', name='Item count off by one (reads one fewer item)',
         patches=[('        for _ in range(hdr["item_count"]):\n            if i >= len(records):',
                   '        for _ in range(hdr["item_count"] - 1):\n            if i >= len(records):')]),
    # Phase A (2026-11-15): target updated for the D1 fix ("continue" replaced "break").
    dict(id='M12', family='record-type', name='Non-item record accepted as an item',
         patches=[('            if not rec or rec[0] != "I":\n                # D1',
                   '            if not rec:\n                # D1')]),
    dict(id='M13', family='recovery', name='Processing stops after an invalid invoice',
         patches=[('            continue\n\n        # Validate: discount > 100%',
                   '            break\n\n        # Validate: discount > 100%')]),
    dict(id='M14', family='accumulator', name='Grand total overwritten instead of accumulated',
         patches=[('        grand_total += inv_total', '        grand_total = inv_total')]),
    dict(id='M15', family='rounding', name='Discount amount not rounded (intermediate precision)',
         patches=[(_DISC, '    disc_amount   = (subtotal * disc_rate / Decimal(100))')]),
    dict(id='M16', family='truncation', name='Line total truncated instead of rounded',
         patches=[('    line_total = _round(Decimal(qty) * unit_price)',
                   '    line_total = (Decimal(qty) * unit_price).quantize(CENT, rounding=ROUND_DOWN)')],
         equivalent=('qty is an integer and unit_price = price_int/100 has at most 2 decimal places, so '
                     'qty*unit_price is always exact to the cent; rounding mode cannot change it.')),
    dict(id='M17', family='implied-decimal', name='Implied decimal shifted (price / 10)',
         patches=[('    unit_price = Decimal(price_int) / Decimal(100)',
                   '    unit_price = Decimal(price_int) / Decimal(10)')]),
    dict(id='M18', family='validation', name='Discount > 100% validation removed',
         patches=[('        if hdr["disc_rate"] > Decimal(100):', '        if False:')],
         equivalent=('The discount field is 4 characters, so int() yields at most 9999 and disc_rate at '
                     'most 99.99; the > 100 branch is unreachable for any record.')),
    dict(id='M19', family='control-total', name='Invoice count not reduced on overflow',
         patches=[('            invoice_count -= 1', '            pass')]),
    # Added in Phase A for the new input-contract and resync rules.
    dict(id='M20', family='signed-value', name='Signed numeric field accepted (sign check removed)',
         patches=[('_DIGITS = re.compile(r"[0-9]+")', '_DIGITS = re.compile(r"[-+]?[0-9]+")')]),
    dict(id='M21', family='record-type', name='Header inside item block consumed (pre-Phase-A D2 behaviour)',
         patches=[('            if rec and rec[0] == "H":\n                # D2',
                   '            if False:\n                # D2')]),
]


def apply(source: str, mutant: dict) -> tuple[str | None, str | None]:
    """Return (patched_source, None) or (None, reason) when the mutant is invalid."""
    if source.count(IMPORT_OLD) != 1:
        return None, 'import line not found exactly once'
    out = source.replace(IMPORT_OLD, IMPORT_NEW)
    for old, new in mutant['patches']:
        n = out.count(old)
        if n != 1:
            return None, f'patch target found {n} times: {old.strip()[:60]!r}'
        out = out.replace(old, new)
    if out == source.replace(IMPORT_OLD, IMPORT_NEW):
        return None, 'patch produced no source change'
    return out, None
