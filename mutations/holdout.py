"""
HOLD-OUT mutant catalogue for the COBOL -> Python pair (K6 hold-out experiment).

Frozen BEFORE the hold-out run (docs/reviews/K6-holdout-protocol.md records the SHA-256 of this file and
tests/test_k6_holdout.py fails if the file changes afterwards). These mutants are NOT part of
mutations/catalog.py, are not dealt in any challenge deck and change no recorded count. They exist only
to measure how a detection rule behaves on regressions it was not designed around.

Each mutant is a list of (old, new) patches; every `old` must occur exactly once in python/invoice.py.
None is claimed equivalent. HC6 and HC7 deliberately touch the numeric-input contract (declared rules D7/D8,
REFUSE_INPUT), the area the refusal-obligation rule is about.
"""
from __future__ import annotations

HOLDOUT = [
    dict(id='HC1', family='scaling', name='Tax rate divided by 1000 instead of 100',
         patches=[('    tax_rate  = Decimal(tax_int)  / Decimal(100)', '    tax_rate  = Decimal(tax_int)  / Decimal(1000)')]),
    dict(id='HC2', family='record-layout', name='Invoice number read from one column too few',
         patches=[('    raw_inv   = record[1:7]', '    raw_inv   = record[1:6]')]),
    dict(id='HC3', family='text', name='Customer name trimmed on the right only',
         patches=[('    cust     = inv["customer"].strip()  # FUNCTION TRIM (D9)',
                   '    cust     = inv["customer"].rstrip()  # FUNCTION TRIM (D9)')]),
    dict(id='HC4', family='control-total', name='Empty-customer error not counted',
         patches=[('            out.append(f"  ERROR INV#{inv_str}: EMPTY CUSTOMER NAME -- SKIPPED")\n            error_count += 1',
                   '            out.append(f"  ERROR INV#{inv_str}: EMPTY CUSTOMER NAME -- SKIPPED")')]),
    dict(id='HC5', family='control-total', name='Overflow error not counted',
         patches=[('            out.append(f"  OVERFLOW INV#{inv_str}: SUBTOTAL EXCEEDS MAX")\n            error_count += 1',
                   '            out.append(f"  OVERFLOW INV#{inv_str}: SUBTOTAL EXCEEDS MAX")')]),
    dict(id='HC6', family='input-contract', name='Numeric fields guessed like NUMVAL (non-digits dropped)',
         patches=[('_DIGITS = re.compile(r"[0-9]+")', '_DIGITS = re.compile(r".+")'),
                  ('    return int(text)', '    return int(re.sub(r"\\D", "", text) or "0")')]),
    dict(id='HC7', family='input-contract', name='One trailing letter accepted in numeric fields',
         patches=[('_DIGITS = re.compile(r"[0-9]+")', '_DIGITS = re.compile(r"[0-9]+[A-Za-z]?")')]),
]


# ── JavaScript -> Python pair: patches apply to pairs/js_pricing/python/pricing.py (HJ5 and HJ6 touch declared rule J3) ──
HOLDOUT_JS = [
    {'id': 'HJ1', 'family': 'business rule', 'name': 'Shipping fee 4.99 became 5.99',
     'patches': [('SHIP_FEE = Decimal("4.99")', 'SHIP_FEE = Decimal("5.99")')]},
    {'id': 'HJ2', 'family': 'business rule', 'name': 'Free-shipping threshold 50 became 60',
     'patches': [('FREE_SHIP_MIN = Decimal("50")', 'FREE_SHIP_MIN = Decimal("60")')]},
    {'id': 'HJ3', 'family': 'rounding', 'name': 'Discount amount not rounded to the cent',
     'patches': [('        disc = _round2(subtotal * coupon / 100)', '        disc = subtotal * coupon / 100')]},
    {'id': 'HJ4', 'family': 'business rule', 'name': 'Coupon cap removed',
     'patches': [('        coupon = MAX_COUPON if order["coupon"] > MAX_COUPON else order["coupon"]',
                  '        coupon = order["coupon"]')]},
    {'id': 'HJ5', 'family': 'input contract', 'name': 'Tax rate with three integer digits accepted',
     'patches': [(r'_RATE = re.compile(r"[0-9]{1,2}(\.[0-9]{1,3})?")', r'_RATE = re.compile(r"[0-9]{1,3}(\.[0-9]{1,3})?")')]},
    {'id': 'HJ6', 'family': 'input contract', 'name': "Coupon parsed with int(): accepts '+5', '1_0'",
     'patches': [('order = {"coupon": int(_check_int(f[3], "coupon", n)),', 'order = {"coupon": int(f[3]),')]},
    {'id': 'HJ7', 'family': 'selection', 'name': 'TOP LINE is the smallest line total',
     'patches': [('    return _fmt(max(totals))', '    return _fmt(min(totals))')]},
    {'id': 'HJ8', 'family': 'control total', 'name': 'SUMMARY ORDERS count one too high',
     'patches': [('out.append("SUMMARY ORDERS " + str(count) + " GRAND " + _fmt(grand))',
                  'out.append("SUMMARY ORDERS " + str(count + 1) + " GRAND " + _fmt(grand))')]},
]


def apply(source: str, mutant: dict) -> tuple[str | None, str | None]:
    """(patched_source, None) or (None, reason) when a patch target is not found exactly once."""
    out = source
    for old, new in mutant['patches']:
        n = out.count(old)
        if n != 1:
            return None, f"{mutant['id']}: patch target found {n} times: {old.strip()[:60]!r}"
        out = out.replace(old, new)
    if out == source:
        return None, f"{mutant['id']}: patch produced no source change"
    return out, None
