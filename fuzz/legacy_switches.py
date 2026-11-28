"""
Legacy switches: the allow-list of COBOL behaviours that the port deliberately
does NOT copy, each written as a small source patch that re-creates exactly
that behaviour inside an in-memory *shadow* of the port.

Spec: .kiro/specs/counterfactual-replay/ (requirements 1.1-1.5).

A switch never changes python/invoice.py. Patches are applied to source text
in memory (same exactly-once rule as mutations/catalog.py) and the result runs
only inside fuzz/shadow_worker.py (a separate `python -I` process).

A switch is credited as the CAUSE of a difference only when the shadow output
equals the real COBOL output byte for byte (fuzz/counterfactual.py). So an
imperfect emulation (NUMVAL_LENIENT is an approximation) can fail to prove a
case, but can never create a false proof.
"""
from __future__ import annotations

import hashlib

SWITCHES: dict[str, dict] = {
    'MERGE_ON_HEADER': dict(
        rules=['D2'],
        title='Header inside an item block is read as an item slot and ignored',
        cobol='invoice.cob:137-146 (PERFORM VARYING ... 9000-READ; IF WS-RTYPE = "I")',
        patches=[(
            '            if rec and rec[0] == "H":\n                # D2',
            '            if False:  # LEGACY D2: COBOL reads the header as an item slot\n                # D2',
        )],
    ),
    'PIC9_8V99_WRAP': dict(
        rules=['D4'],
        title='Line total and subtotal keep only 8 integer digits (PIC 9(8)V99, no ON SIZE ERROR)',
        cobol='invoice.cob:63-64, 237-240',
        patches=[
            ('    line_total = _round(Decimal(qty) * unit_price)\n',
             '    line_total = _round(Decimal(qty) * unit_price) % Decimal("100000000")  # LEGACY D4\n'),
            ('                subtotal += line_total\n',
             '                subtotal = (subtotal + line_total) % Decimal("100000000")  # LEGACY D4\n'),
        ],
    ),
    'EDIT_7_DIGITS': dict(
        rules=['D4b', 'D6'],
        title='Printed amounts keep only 7 integer digits (PIC ZZZZZZ9.99)',
        cobol='invoice.cob:79, 242, 278-317',
        patches=[(
            '    s = f"{value:.2f}"\n    return s.rjust(10)',
            '    s = f"{value % Decimal(\'10000000\'):.2f}"  # LEGACY D4b/D6\n    return s.rjust(10)',
        )],
    ),
    'STALE_FOOTER': dict(
        rules=['D5'],
        title='After OVERFLOW the footer is still printed with the previous invoice\'s values and TOTAL 0',
        cobol='invoice.cob:147-148 (4100 runs after 4000 exits), 253-264',
        patches=[
            ('    grand_total   = Decimal("0")\n',
             '    grand_total   = Decimal("0")\n'
             '    disc_amount = disc_subtotal = tax_amount = Decimal("0")  # LEGACY D5: WORKING-STORAGE\n'),
            ('            invoice_count -= 1\n            continue\n',
             '            invoice_count -= 1\n'
             '            write_inv_footer(subtotal, disc_amount, disc_subtotal, tax_amount,'
             ' Decimal("0"), out)  # LEGACY D5\n'
             '            continue\n'),
        ],
    ),
    'NUMVAL_LENIENT': dict(
        rules=['D7', 'D8'],
        title='Numeric fields parsed leniently like FUNCTION NUMVAL, then moved to unsigned PIC 9(n)',
        cobol='invoice.cob:158-161, 221-222',
        patches=[(
            '    if not _DIGITS.fullmatch(text):\n',
            '    if not _DIGITS.fullmatch(text):\n'
            '        # LEGACY D7/D8 (approximation of NUMVAL; credited only on a byte-exact match)\n'
            '        _m = re.fullmatch(r"([+-]?)([0-9]*)(?:\\.([0-9]*))?([+-]?)", text.replace(" ", ""))\n'
            '        if _m is None or (_m.group(1) and _m.group(4)) or not (_m.group(2) or _m.group(3)):\n'
            '            return 0\n'
            '        return int(_m.group(2) or "0") % (10 ** len(raw))\n',
        )],
    ),
}

ORDER = list(SWITCHES)  # canonical order; makes variant keys deterministic


def canonical(switch_ids) -> tuple[str, ...]:
    ids = set(switch_ids)
    unknown = ids - set(SWITCHES)
    if unknown:
        raise ValueError(f'unknown legacy switch(es): {sorted(unknown)}')
    return tuple(s for s in ORDER if s in ids)


def key(switch_ids) -> str:
    return '+'.join(canonical(switch_ids)) or 'PORT'


def build_shadow(source: str, switch_ids) -> tuple[str | None, str | None]:
    """Return (shadow_source, None) or (None, reason). Pure text transform."""
    out = source
    for sid in canonical(switch_ids):
        for old, new in SWITCHES[sid]['patches']:
            n = out.count(old)
            if n != 1:
                return None, f'{sid}: patch target found {n} times: {old.strip()[:60]!r}'
            out = out.replace(old, new)
    return out, None


def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode('utf-8')).hexdigest()
