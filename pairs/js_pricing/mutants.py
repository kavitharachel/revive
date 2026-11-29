"""
Seeded changes to the Python port of the js-python pair (12). Written before any challenge run of
this pair; none was tuned against the engine. One is an equivalent change, with its proof.

Each patch is applied exactly once to pairs/js_pricing/python/pricing.py in memory.
"""
from __future__ import annotations

MUTANTS = [
    {'id': 'JM1', 'name': 'Free shipping from 50.00 became strictly above 50.00', 'family': 'boundary',
     'patches': [('ship = ZERO if subtotal >= FREE_SHIP_MIN else SHIP_FEE',
                  'ship = ZERO if subtotal > FREE_SHIP_MIN else SHIP_FEE')]},
    {'id': 'JM2', 'name': 'Coupon cap raised from 30 % to 35 %', 'family': 'business rule',
     'patches': [('MAX_COUPON = 30\n', 'MAX_COUPON = 35\n')]},
    {'id': 'JM3', 'name': "Banker's rounding instead of half-up", 'family': 'rounding',
     'patches': [('from decimal import Decimal, ROUND_HALF_UP\n', 'from decimal import Decimal, ROUND_HALF_EVEN\n'),
                 ('rounding=ROUND_HALF_UP)', 'rounding=ROUND_HALF_EVEN)')]},
    {'id': 'JM4', 'name': 'Tax computed before the discount', 'family': 'calculation order',
     'patches': [('taxable = subtotal - disc + ship', 'taxable = subtotal + ship')]},
    {'id': 'JM5', 'name': 'Shipping left out of the taxable amount', 'family': 'calculation order',
     'patches': [('taxable = subtotal - disc + ship', 'taxable = subtotal - disc'),
                 ('total = _round2(taxable + tax)', 'total = _round2(taxable + tax + ship)')]},
    {'id': 'JM6', 'name': 'Grand total adds subtotals instead of order totals', 'family': 'accumulation',
     'patches': [('grand = grand + total', 'grand = grand + subtotal')]},
    {'id': 'JM7', 'name': "Quantity parsed with int(): accepts '1_0', '+5', non-ASCII digits", 'family': 'input contract',
     'patches': [('qty = int(_check_int(f[2], "quantity", n))', 'qty = int(f[2])')]},
    {'id': 'JM8', 'name': 'TOP LINE taken from the first line only', 'family': 'selection',
     'patches': [('_top(order["items"])', '_top(order["items"][:1])')]},
    {'id': 'JM9', 'name': 'Orders without lines counted in SUMMARY ORDERS', 'family': 'control total',
     'patches': [('            out.append("  NO ITEMS")\n            order = None\n',
                  '            out.append("  NO ITEMS")\n            count += 1\n            order = None\n')]},
    {'id': 'JM10', 'name': 'Grand total addition reordered (total + grand)', 'family': 'equivalent',
     'equivalent': True,
     'proof': 'Addition is commutative for Decimal (exact here) and for IEEE-754 doubles (round(a+b) = '
              'round(b+a)), so the output is identical for every input, with or without legacy switches.',
     'patches': [('grand = grand + total', 'grand = total + grand')]},
    {'id': 'JM11', 'name': 'Discount subtracted a second time from the total', 'family': 'calculation',
     'patches': [('total = _round2(taxable + tax)', 'total = _round2(taxable + tax - disc)')]},
    {'id': 'JM12', 'name': 'Prices with three decimals accepted', 'family': 'input contract',
     'patches': [('_MONEY = re.compile(r"[0-9]{1,7}(\\.[0-9]{1,2})?")',
                  '_MONEY = re.compile(r"[0-9]{1,7}(\\.[0-9]{1,3})?")')]},
]


def apply(source: str, mutant: dict) -> tuple[str | None, str | None]:
    out = source
    for old, new in mutant['patches']:
        n = out.count(old)
        if n != 1:
            return None, f"{mutant['id']}: patch target found {n} times: {old.strip()[:60]!r}"
        out = out.replace(old, new)
    return out, None
