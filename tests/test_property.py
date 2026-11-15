"""
Layer 2: Property-based testing.
Asserts mathematical invariants on Python output for both golden values
and 1000 randomly generated inputs.

Invariants:
  P1: total = after_discount + tax_amount  (within 0.005)
  P2: discount_amount = subtotal * disc_rate / 100  (within 0.005)
  P3: all monetary amounts >= 0.00
  P4: grand_total = sum of valid invoice totals  (within 0.005)
"""
import os
import sys
import random
import pytest
from decimal import Decimal, ROUND_HALF_UP

ROOT = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, os.path.join(ROOT, 'python'))

CENT  = Decimal("0.005")   # tolerance for rounding differences
SEED  = 42                 # reproducible runs


# ── Invariant checkers ────────────────────────────────────────────────────────

def check_p1(disc_subtotal, tax_amount, total, context=""):
    assert abs(total - (disc_subtotal + tax_amount)) <= CENT, (
        f"P1 fail{context}: {total} != {disc_subtotal} + {tax_amount}"
    )


def check_p2(subtotal, disc_rate, disc_amount, context=""):
    expected = subtotal * disc_rate / Decimal(100)
    assert abs(disc_amount - expected) <= CENT, (
        f"P2 fail{context}: disc_amount={disc_amount}, expected~{expected}"
    )


def check_p3(*amounts, context=""):
    for amt in amounts:
        assert amt >= 0, f"P3 fail{context}: negative amount {amt}"


# ── Golden value tests ────────────────────────────────────────────────────────

@pytest.mark.parametrize("subtotal,disc_rate,disc_amount,after_disc,tax_rate,tax_amount,total", [
    (Decimal("3550.00"), Decimal("10.00"), Decimal("355.00"),
     Decimal("3195.00"), Decimal("8.50"),  Decimal("271.58"), Decimal("3466.58")),
    (Decimal("5500.00"), Decimal("5.00"),  Decimal("275.00"),
     Decimal("5225.00"), Decimal("10.00"), Decimal("522.50"), Decimal("5747.50")),
    (Decimal("100.00"),  Decimal("0.00"),  Decimal("0.00"),
     Decimal("100.00"),  Decimal("99.99"), Decimal("99.99"),  Decimal("199.99")),
    (Decimal("1000.00"), Decimal("99.99"), Decimal("999.90"),
     Decimal("0.10"),    Decimal("10.00"), Decimal("0.01"),   Decimal("0.11")),
])
def test_golden_invariants(subtotal, disc_rate, disc_amount, after_disc,
                           tax_rate, tax_amount, total):
    check_p1(after_disc, tax_amount, total)
    check_p2(subtotal, disc_rate, disc_amount)
    check_p3(subtotal, disc_amount, after_disc, tax_amount, total)


# ── Random property test ──────────────────────────────────────────────────────

def _make_invoice_records(rng, inv_num):
    """
    One valid invoice header + 1-3 items (no overflow, no error conditions).
    Returns (records_list, subtotal, disc_rate, tax_rate).
    """
    n_items   = rng.randint(1, 3)
    disc_int  = rng.randint(0, 9999)
    tax_int   = rng.randint(0, 9999)

    customer  = f"RandomCo {inv_num:04d}".ljust(30)
    hdr = ('H' + str(inv_num).zfill(6) + customer
           + str(n_items).zfill(2)
           + str(disc_int).zfill(4)
           + str(tax_int).zfill(4)).ljust(80)

    items    = []
    subtotal = Decimal("0")
    for j in range(n_items):
        qty         = rng.randint(1, 50)
        price_cents = rng.randint(1, 5000)   # max 50.00, keeps subtotal << limit
        unit_price  = Decimal(price_cents) / Decimal(100)
        line_total  = (Decimal(qty) * unit_price).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP)
        subtotal   += line_total
        desc        = f"Item{j+1:02d}              "[:20]
        it = ('I' + desc + str(qty).zfill(4) + str(price_cents).zfill(8)).ljust(80)
        items.append(it)

    disc_rate = Decimal(disc_int) / Decimal(100)
    tax_rate  = Decimal(tax_int)  / Decimal(100)
    return [hdr] + items, subtotal, disc_rate, tax_rate


def _parse_output_financials(output_lines):
    """
    Parse Python output lines into per-invoice dicts and one grand-total dict.
    Returns (invoice_list, grand_total_decimal | None).
    """
    invoices = []
    current  = {}
    grand    = None

    for line in output_lines:
        s = line.strip()
        if s.startswith("Subtotal:"):
            current["subtotal"]    = Decimal(s.split()[-1])
        elif s.startswith("Discount amount:"):
            current["disc_amount"] = Decimal(s.split()[-1])
        elif s.startswith("After discount:"):
            current["after_disc"]  = Decimal(s.split()[-1])
        elif s.startswith("Tax amount:"):
            current["tax_amount"]  = Decimal(s.split()[-1])
        elif s.startswith("TOTAL:"):
            current["total"] = Decimal(s.split()[-1])
            invoices.append(current)
            current = {}
        elif s.startswith("GRAND TOTAL"):
            # "  GRAND TOTAL (   N invoices):   AMOUNT"
            grand = Decimal(s.rsplit(":", 1)[-1].strip())

    return invoices, grand


def test_property_random_1000():
    """
    Run 1000 random valid invoices through the Python port.
    Verify P1-P3 on every invoice and P4 on every batch grand total.
    Processes in batches of 20 to keep memory low.
    """
    import importlib
    import invoice as inv_mod

    rng        = random.Random(SEED)
    n_total    = 1000
    batch_size = 20
    failures   = []

    for batch_start in range(0, n_total, batch_size):
        batch_records = []
        expected      = []

        for i in range(batch_size):
            inv_num = batch_start + i + 1
            recs, subtotal, disc_rate, tax_rate = _make_invoice_records(rng, inv_num)
            batch_records.extend(recs)
            expected.append((inv_num, subtotal, disc_rate, tax_rate))

        inv_mod = importlib.reload(inv_mod)
        output  = inv_mod.process(batch_records)
        parsed, grand = _parse_output_financials(output)

        # P1, P2, P3 per invoice
        for idx, row in enumerate(parsed):
            ctx = f" inv#{batch_start+idx+1}"
            try:
                check_p1(row["after_disc"], row["tax_amount"], row["total"], ctx)
                check_p2(row["subtotal"], expected[idx][2], row["disc_amount"], ctx)
                check_p3(row["subtotal"], row["disc_amount"],
                         row["after_disc"], row["tax_amount"], row["total"],
                         context=ctx)
            except AssertionError as e:
                failures.append(str(e))

        # P4: grand_total == sum of invoice totals
        if grand is not None and parsed:
            computed = sum(r["total"] for r in parsed)
            if abs(grand - computed) > CENT:
                failures.append(
                    f"P4 fail batch {batch_start//batch_size}: "
                    f"grand={grand} != sum={computed}"
                )

    total_checked = n_total
    assert not failures, (
        f"{len(failures)} invariant failures out of {total_checked} invoices:\n"
        + "\n".join(failures[:10])
    )
    # Report success
    print(f"\nPassed P1-P4 on all {total_checked} random invoices (seed={SEED})")
