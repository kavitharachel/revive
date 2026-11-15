"""
Generate fixed-width COBOL test data files for REVIVE.
Record layout (80 chars):
  Header: H + inv(6) + customer(30) + count(2) + disc(4) + tax(4) + filler(33)
  Item:   I + desc(20) + qty(4) + price(8) + filler(47)
"""
import os

BASE = os.path.join(os.path.dirname(__file__), '..', 'cobol', 'testdata')
os.makedirs(BASE, exist_ok=True)

def hdr(inv, customer, count, disc_pct_x100, tax_pct_x100):
    """disc_pct_x100: integer, e.g. 1000 = 10.00%, 9999 = 99.99%"""
    r = (
        'H'
        + str(inv).zfill(6)
        + customer.ljust(30)
        + str(count).zfill(2)
        + str(disc_pct_x100).zfill(4)
        + str(tax_pct_x100).zfill(4)
    )
    return r.ljust(80)

def item(desc, qty, price_cents):
    """price_cents: integer cents, e.g. 10000 = 100.00"""
    r = (
        'I'
        + desc.ljust(20)
        + str(qty).zfill(4)
        + str(price_cents).zfill(8)
    )
    return r.ljust(80)

def write(filename, records):
    path = os.path.join(BASE, filename)
    with open(path, 'w', encoding='ascii', newline='\n') as f:
        for rec in records:
            assert len(rec) == 80, f"Bad length {len(rec)}: [{rec}]"
            f.write(rec + '\n')
    print(f"Wrote {len(records)} records -> {path}")

# ── BASIC ──────────────────────────────────────────────────────────────────
# Invoice 1: Acme, 3 items, 10.00% disc, 8.50% tax
# Item totals: 10x100.00=1000.00, 5x500.00=2500.00, 2x25.00=50.00
# Subtotal=3550.00, disc=355.00, after=3195.00, tax=271.58, total=3466.58
write('input_basic.dat', [
    hdr(1, 'Acme Corporation',    3, 1000, 850),
    item('Widget Pro',            10, 1000000),   # 10 x 100.00
    item('Support Package',        5, 5000000),   # 5  x 500.00 -- wait, price field is 8 digits = 9(6)V99
    # 9(6)V99 means 6 digits before decimal, 2 after = max 999999.99
    # stored as 8 raw digits: XXXXXXYY where XX=integer part, YY=cents
    # price_cents here means the 8-digit raw value: 00010000 = 100.00
    # So we pass: 10000 = 100.00, 50000 = 500.00, 2500 = 25.00
])

# Re-do with correct price encoding:
# 8 digits stored = 6 integer digits + 2 decimal digits
# 100.00 -> 00010000, 500.00 -> 00050000, 25.00 -> 00002500
write('input_basic.dat', [
    hdr(1, 'Acme Corporation',    3, 1000, 850),
    item('Widget Pro',            10, 10000),     # 00010000 = 100.00
    item('Support Package',        5, 50000),     # 00050000 = 500.00
    item('Gadget Deluxe',          2,  2500),     # 00002500 =  25.00
    hdr(2, 'Globex Industries',   2,  500, 1000),
    item('Premium Service',        1, 500000),    # 00500000 = 5000.00
    item('Standard Unit',          4, 12500),     # 00012500 =  125.00
    hdr(3, 'Initech Solutions',   1,    0,    0),
    item('Basic Component',      100,  1000),     # 00001000 =  10.00
])

# ── EDGE ───────────────────────────────────────────────────────────────────
# Invoice 4: 33.33% disc, 7.00% tax, rounding-sensitive prices
# Invoice 5: 0% disc, 99.99% tax (maximum tax boundary)
# Invoice 6: 99.99% disc (maximum valid discount), 10.00% tax
write('input_edge.dat', [
    hdr(4, 'Rounding Test Co',    2, 3333,  700),
    item('Precision Part',         3, 33333),     # 3 x 333.33 = 999.99
    item('Half-Penny Item',        7,   143),     # 7 x 1.43 = 10.01
    hdr(5, 'Zero Discount Co',    1,    0, 9999),
    item('Tax Nightmare',          1, 10000),     # 1 x 100.00, 99.99% tax
    hdr(6, 'Max Discount Co',     1, 9999, 1000),
    item('Nearly Free Item',       1, 100000),    # 1 x 1000.00, 99.99% disc
])

# ── INVALID ────────────────────────────────────────────────────────────────
# Invoice 8: empty customer name -> ERROR, invoice skipped
# Invoice 9: zero-quantity item -> WARN, item skipped; valid item follows
# Invoice 10: valid invoice after errors (proves recovery)
empty_customer = hdr(8, '', 1, 0, 500)  # customer=' '*30

write('input_invalid.dat', [
    empty_customer,
    item('Normal Item',            1,  5000),
    hdr(9,  'Zero Qty Test Co',   2,    0,  500),
    item('Zero Quantity Item',     0, 10000),     # qty=0 -> WARN
    item('After Warning',          1,  2000),     # valid line after warn
    hdr(10, 'Recovery Test Co',   1, 1000,  500),
    item('Recovery Item',          2,  5000),
])

print("All test data files written.")
