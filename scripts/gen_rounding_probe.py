"""
Generate input_rounding.dat: a scenario designed so that HALF_EVEN and HALF_UP
diverge on disc_amount.

Design:
  Invoice 11: 1 item, price=0.20 qty=10 -> subtotal=2.00
              disc_int=250 (2.50%): disc_amount = 2.00 * 2.50 / 100 = 0.05 -- same
  
  Better: subtotal=0.20, disc=2.50% -> 0.005 -> diverge
  1 item, price=0.20, qty=1 -> subtotal=0.20; disc_int=250
    disc_amount = 0.20 * 250 / 10000 = 0.005
    HALF_EVEN -> 0.00, HALF_UP -> 0.01

  Invoice 11: qty=1, price=0.20 (raw 00000020), disc=2.50% (0250), tax=0%
  Invoice 12: qty=1, price=0.20, disc=5.00% (0500) -> 0.20*5/100=0.01 -> same (no midpoint)

Let's add two cases that together prove the rounding mode:
  Inv 11: subtotal=0.20, disc=2.50% -> disc_amount=0.005 -> EVEN=0.00
  Inv 12: subtotal=0.30, disc=2.50% -> disc_amount=0.0075 -> EVEN=0.01, UP=0.01 (>0.5 so same)
  Inv 13: subtotal=0.20, disc=12.50% -> 0.025 -> EVEN=0.02, UP=0.03 -- visible divergence!

Actually inv 13 is best: 
  price=0.10, qty=2 -> subtotal=0.20, disc_int=1250 (12.50%)
  disc_amount = 0.20 * 1250 / 10000 = 0.025
  HALF_EVEN (even digit before 5 is 2 -> round down) = 0.02
  HALF_UP = 0.03
"""
import os
BASE = os.path.join(os.path.dirname(__file__), '..', 'cobol', 'testdata')

def hdr(inv, customer, count, disc_int, tax_int):
    r = ('H' + str(inv).zfill(6) + customer.ljust(30)
         + str(count).zfill(2) + str(disc_int).zfill(4) + str(tax_int).zfill(4))
    return r.ljust(80)

def item(desc, qty, price_cents):
    r = 'I' + desc.ljust(20) + str(qty).zfill(4) + str(price_cents).zfill(8)
    return r.ljust(80)

records = [
    # Invoice 11: subtotal=0.20, disc=2.50% -> disc_amount=0.005 -> EVEN=0.00
    hdr(11, 'Rounding Probe Even', 1, 250, 0),
    item('Tiny Item', 2, 10),           # qty=2, price=0.10 -> 0.20

    # Invoice 12: subtotal=0.30, disc=2.50% -> disc_amount=0.0075 -> both=0.01 (control)
    hdr(12, 'Rounding Probe Ctrl', 1, 250, 0),
    item('Control Item', 3, 10),        # qty=3, price=0.10 -> 0.30

    # Invoice 13: subtotal=0.20, disc=12.50% -> disc_amount=0.025 -> EVEN=0.02, UP=0.03
    hdr(13, 'Rounding Probe 025', 1, 1250, 0),
    item('Quarter-Cent Item', 2, 10),   # qty=2, price=0.10 -> 0.20
]

path = os.path.join(BASE, 'input_rounding.dat')
with open(path, 'w', encoding='ascii', newline='\n') as f:
    for rec in records:
        assert len(rec) == 80, f"Bad len {len(rec)}: {rec}"
        f.write(rec + '\n')
print(f"Wrote {len(records)} records -> {path}")
for r in records:
    print(f"  [{r}]")
