"""
Probe to find values where ROUND_HALF_EVEN and ROUND_HALF_UP diverge.
Used to design M1 mutation test data.
"""
from decimal import Decimal, ROUND_HALF_EVEN, ROUND_HALF_UP

CENT = Decimal("0.01")

cases = [
    # (label, subtotal_cents_str, disc_int)
    # disc_amount = subtotal * disc_int / 10000
    ("0.50% of 1.00",   "1.00",   50),   # = 0.005 -> EVEN=0.00, UP=0.01
    ("0.50% of 3.00",   "3.00",   50),   # = 0.015 -> EVEN=0.02, UP=0.02 (same)
    ("0.50% of 1.00+",  "1.00",   50),
    ("1.50% of 1.00",   "1.00",  150),   # = 0.015 -> EVEN=0.02, UP=0.02
    ("2.50% of 1.00",   "1.00",  250),   # = 0.025 -> EVEN=0.02, UP=0.03 DIVERGE
    ("2.50% of 2.00",   "2.00",  250),   # = 0.050 -> both 0.05
    ("0.50% of 10.00", "10.00",   50),   # = 0.050 -> both 0.05
    ("0.50% of 100.00","100.00",  50),   # = 0.500 -> EVEN=0.50 UP=0.50 same
    ("tax: 99.99% of 0.10", "0.10", 9999), # 0.10 * 9999 / 10000 = 0.09999 -> both 0.10
    # For tax: disc_subtotal * tax_int / 10000
    # 0.10 * 500 / 10000 = 0.005 -> EVEN=0.00, UP=0.01
    ("tax: 5% of 0.10", "0.10",  500),
]

print(f"{'Case':<30} {'val':>12} {'HALF_EVEN':>10} {'HALF_UP':>10} {'diverge':>8}")
print("-" * 76)
for label, sub_str, rate_int in cases:
    sub  = Decimal(sub_str)
    rate = Decimal(rate_int)
    val  = sub * rate / Decimal(10000)
    he   = val.quantize(CENT, ROUND_HALF_EVEN)
    hu   = val.quantize(CENT, ROUND_HALF_UP)
    flag = "*** YES ***" if he != hu else ""
    print(f"{label:<30} {str(val):>12} {str(he):>10} {str(hu):>10} {flag}")

print()
print("Summary: cases where HALF_EVEN != HALF_UP:")
found = []
# Search systematically: subtotals 0.10..100.00 step 0.10, rates 1..9999
for sub_cents in range(10, 10001, 10):
    sub = Decimal(sub_cents) / Decimal(100)
    for rate_int in range(1, 10000, 1):
        val = sub * Decimal(rate_int) / Decimal(10000)
        he  = val.quantize(CENT, ROUND_HALF_EVEN)
        hu  = val.quantize(CENT, ROUND_HALF_UP)
        if he != hu:
            found.append((sub, rate_int, val, he, hu))
            if len(found) >= 10:
                break
    if len(found) >= 10:
        break

for sub, rate_int, val, he, hu in found:
    disc_pct = rate_int / 100
    print(f"  subtotal={sub}, disc_int={rate_int} ({disc_pct:.2f}%): "
          f"val={val}, EVEN={he}, UP={hu}")
