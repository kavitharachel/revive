"""
REVIVE: Python port of invoice.cob (GnuCOBOL 3.2.0)
Kiroween 2026 -- Resurrection Category

Behavioral contract: .kiro/steering/cobol-rules.md
Verification:        .kiro/steering/verification.md

Rounding rules (derived from real COBOL execution + golden files):
  - GnuCOBOL 3.2.0 on Windows: `COMPUTE ... ROUNDED` uses ROUND_HALF_UP
    (nearest-away-from-zero for positive values), NOT banker's rounding.
  - Verified: 0.20 * 2.50% = 0.005 -> COBOL output 0.01 (HALF_UP, not HALF_EVEN=0.00)
  - Verified: 0.20 * 12.50% = 0.025 -> COBOL output 0.03 (HALF_UP, not HALF_EVEN=0.02)
  - Applied to: line_total, disc_amount, disc_subtotal, tax_amount.
  - NOT applied to: inv_total (plain addition, no ROUNDED clause).

Output format (reverse-engineered from COBOL PIC clauses and golden files):
  - Amounts    PIC ZZZZZZ9.99  -> right-justified in 9 chars, 2dp  (e.g. "   1000.00")
  - Grand tot  PIC 9(10)V99    -> right-justified in 12 chars, 2dp (e.g. "   10214.08")
  - Rates      PIC Z9.99       -> right-justified in 5 chars, 2dp  (e.g. " 10.00")
  - Counts     PIC ZZZ9        -> right-justified in 4 chars       (e.g. "   3")
  - Inv#       PIC 9(6)        -> zero-padded 6 digits             (e.g. "000001")
"""

from __future__ import annotations

import re
import sys
import os
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation


class RecordFormatError(ValueError):
    """
    A numeric field is outside the unsigned PIC 9 record contract
    (signs, letters, embedded spaces). COBOL FUNCTION NUMVAL guesses a value
    for such input (e.g. "1 2" -> 12, "-500" -> 500); the port refuses it
    rather than guess a money amount. See docs/CHANGES-phaseA.md (D7, D8).
    """


_DIGITS = re.compile(r"[0-9]+")


def _field_int(raw: str, field: str, lineno: int | None) -> int:
    """Parse an unsigned PIC 9 field. Blank means 0 (as before)."""
    text = raw.strip()
    if not text:
        return 0
    if not _DIGITS.fullmatch(text):
        where = f"record {lineno}" if lineno is not None else "record"
        raise RecordFormatError(f"{where}: field {field}={raw!r} is not an unsigned number")
    return int(text)

# ── Rounding helpers ──────────────────────────────────────────────────────────

CENT = Decimal("0.01")


def _round(value: Decimal) -> Decimal:
    """
    Matches GnuCOBOL 3.2.0 ROUNDED on Windows.
    Verified by real COBOL execution (see golden/output_rounding.txt):
      0.20 * 2.50% / 100 = 0.005 -> COBOL gives 0.01 (ROUND_HALF_UP)
      0.20 * 12.50% / 100 = 0.025 -> COBOL gives 0.03 (ROUND_HALF_UP)
    GnuCOBOL default ROUNDED = NEAREST-AWAY-FROM-ZERO for positive values = HALF_UP.
    NOT banker's rounding (ROUND_HALF_EVEN) as the COBOL standard technically specifies.
    """
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


# ── Formatting helpers ────────────────────────────────────────────────────────

def fmt_amt(value: Decimal) -> str:
    """
    PIC ZZZZZZ9.99 -- 10-char field: 7 integer digits (leading-space), dot, 2 decimal.
    Examples from golden: '   1000.00' (10 chars), '     50.00', '  10214.08'
    """
    s = f"{value:.2f}"
    return s.rjust(10)


def fmt_grand(value: Decimal) -> str:
    """Grand total: same PIC ZZZZZZ9.99 picture, same 10-char width."""
    return fmt_amt(value)


def fmt_rate(value: Decimal) -> str:
    """
    PIC Z9.99 -- 5-char field: 2 integer digits (leading-space), 2 decimal.
    Examples: ' 10.00', '  8.50', '  0.00', '99.99'
    """
    s = f"{value:.2f}"
    return s.rjust(5)


def fmt_count(value: int) -> str:
    """PIC ZZZ9 -- 4 chars, right-justified."""
    return str(value).rjust(4)


def fmt_inv(value: int) -> str:
    """PIC 9(6) -- zero-padded 6-digit invoice number."""
    return str(value).zfill(6)


SEP = "-" * 80


# ── Record parsers ────────────────────────────────────────────────────────────

def parse_header(record: str, lineno: int | None = None) -> dict:
    """
    Parse an 'H' header record (80 chars).
    Layout: H + inv(6) + customer(30) + count(2) + disc4(4) + tax4(4) + filler
    disc4/tax4: raw 4-digit integer, divide by 100 to get percentage.
    """
    # COBOL uses 1-based substring: INPUT-RECORD(2:6) = chars 2..7 = Python [1:7]
    raw_inv   = record[1:7]
    raw_cust  = record[7:37]
    raw_count = record[37:39]
    raw_disc  = record[39:43]
    raw_tax   = record[43:47]

    inv_num    = _field_int(raw_inv, "inv_num", lineno)
    customer   = raw_cust  # preserve as-is; trim only for display/validation
    item_count = _field_int(raw_count, "item_count", lineno)
    disc_int   = _field_int(raw_disc, "disc_rate", lineno)
    tax_int    = _field_int(raw_tax, "tax_rate", lineno)

    # COMPUTE WS-DISC-RATE = WS-DISC-INT / 100  (PIC 99V99, no ROUNDED)
    # integer division in COBOL decimal arithmetic: 1000 / 100 = 10.00
    disc_rate = Decimal(disc_int) / Decimal(100)
    tax_rate  = Decimal(tax_int)  / Decimal(100)

    return {
        "inv_num":    inv_num,
        "customer":   customer,
        "item_count": item_count,
        "disc_rate":  disc_rate,   # e.g. Decimal("10.00")
        "tax_rate":   tax_rate,
    }


def parse_item(record: str, lineno: int | None = None) -> dict:
    """
    Parse an 'I' item record (80 chars).
    Layout: I + desc(20) + qty(4) + price8(8) + filler
    price8: raw 8-digit integer, divide by 100 to get price.
    """
    raw_desc  = record[1:21]
    raw_qty   = record[21:25]
    raw_price = record[25:33]

    qty_int   = _field_int(raw_qty, "qty", lineno)
    price_int = _field_int(raw_price, "price", lineno)

    # COMPUTE WS-UNIT-PRICE = WS-PRICE-INT / 100
    unit_price = Decimal(price_int) / Decimal(100)

    return {
        "desc":       raw_desc,        # 20 chars, as-is (trim for display)
        "qty":        qty_int,
        "unit_price": unit_price,
        "raw_qty":    raw_qty,         # keep raw 4-char string for output
    }


# ── Processing ────────────────────────────────────────────────────────────────

def process_item(item: dict, lines: list[str]) -> tuple[Decimal, bool]:
    """
    Process one line item. Returns (line_total, contributed_to_subtotal).
    Appends output lines as a side effect (matching COBOL paragraph order).
    """
    desc      = item["desc"]
    qty       = item["qty"]
    unit_price = item["unit_price"]
    raw_qty   = item["raw_qty"]

    if qty == 0:
        desc_trimmed = desc.strip()  # FUNCTION TRIM (D9)
        lines.append(f"    WARN: '{desc_trimmed}' QTY=0, SKIPPED")
        return Decimal("0"), False

    # COMPUTE WS-LINE-TOTAL ROUNDED = WS-QUANTITY * WS-UNIT-PRICE
    line_total = _round(Decimal(qty) * unit_price)

    amt_str  = fmt_amt(line_total)
    desc_trimmed = desc.strip()  # FUNCTION TRIM (D9)
    lines.append(f"    {desc_trimmed}  qty={raw_qty}  total={amt_str}")

    return line_total, True


def compute_totals(subtotal: Decimal, disc_rate: Decimal,
                   tax_rate: Decimal) -> tuple[Decimal, Decimal, Decimal, Decimal]:
    """
    Compute discount, after-discount, tax, total.
    Matches COBOL paragraph 4000-COMPUTE-TOTALS exactly.
    Returns (disc_amount, disc_subtotal, tax_amount, inv_total).
    """
    # COMPUTE WS-DISC-AMOUNT ROUNDED = WS-INV-SUBTOTAL * WS-DISC-RATE / 100
    disc_amount   = _round(subtotal * disc_rate / Decimal(100))
    # COMPUTE WS-DISC-SUBTOTAL ROUNDED = WS-INV-SUBTOTAL - WS-DISC-AMOUNT
    disc_subtotal = _round(subtotal - disc_amount)
    # COMPUTE WS-TAX-AMOUNT ROUNDED = WS-DISC-SUBTOTAL * WS-TAX-RATE / 100
    tax_amount    = _round(disc_subtotal * tax_rate / Decimal(100))
    # COMPUTE WS-INV-TOTAL = WS-DISC-SUBTOTAL + WS-TAX-AMOUNT  (no ROUNDED)
    inv_total     = disc_subtotal + tax_amount

    return disc_amount, disc_subtotal, tax_amount, inv_total


# ── Report generation ─────────────────────────────────────────────────────────

def write_report_header(out: list[str]) -> None:
    """COBOL paragraph 1000-WRITE-HEADER."""
    out.append(SEP)
    out.append("  REVIVE INVOICE PROCESSING SYSTEM")
    out.append("  Kiroween 2026 -- Resurrection Category")
    out.append(SEP)


def write_inv_header(inv: dict, out: list[str]) -> None:
    """COBOL paragraph 2300-WRITE-INV-HEADER."""
    out.append(SEP)
    inv_str  = fmt_inv(inv["inv_num"])
    cust     = inv["customer"].strip()  # FUNCTION TRIM (D9)
    disc_str = fmt_rate(inv["disc_rate"])
    tax_str  = fmt_rate(inv["tax_rate"])
    out.append(f"  Invoice: {inv_str}  Customer: {cust}")
    out.append(f"  Discount: {disc_str}%")
    out.append(f"  Tax rate: {tax_str}%")
    out.append("  Items:")


def write_inv_footer(subtotal: Decimal, disc_amount: Decimal,
                     disc_subtotal: Decimal, tax_amount: Decimal,
                     inv_total: Decimal, out: list[str]) -> None:
    """COBOL paragraph 4100-WRITE-INV-FOOTER."""
    out.append(f"  Subtotal:        {fmt_amt(subtotal)}")
    out.append(f"  Discount amount: {fmt_amt(disc_amount)}")
    out.append(f"  After discount:  {fmt_amt(disc_subtotal)}")
    out.append(f"  Tax amount:      {fmt_amt(tax_amount)}")
    out.append(f"  TOTAL:           {fmt_amt(inv_total)}")


def write_report_footer(invoice_count: int, grand_total: Decimal,
                        error_count: int, out: list[str]) -> None:
    """COBOL paragraph 8000-WRITE-FOOTER."""
    out.append(SEP)
    cnt_str = fmt_count(invoice_count)
    amt_str = fmt_grand(grand_total)
    out.append(f"  GRAND TOTAL ({cnt_str} invoices): {amt_str}")
    err_str = fmt_count(error_count)
    out.append(f"  Errors/warnings: {err_str}")
    out.append(SEP)


# ── Main processing loop ──────────────────────────────────────────────────────

def process(records: list[str]) -> list[str]:
    """
    Process a list of input records (strings, no trailing newlines).
    Returns a list of output lines (no trailing newlines).
    Mirrors COBOL 0000-MAIN paragraph structure exactly.
    """
    out: list[str] = []
    invoice_count = 0
    error_count   = 0
    grand_total   = Decimal("0")

    write_report_header(out)

    i = 0
    while i < len(records):
        rec = records[i]
        if not rec:
            i += 1
            continue
        rtype = rec[0]

        if rtype != "H":
            i += 1
            continue

        # ── Parse and validate invoice header ────────────────────
        hdr = parse_header(rec, i + 1)
        i += 1

        customer_trimmed = hdr["customer"].strip()

        # Validate: empty customer
        if not customer_trimmed:
            inv_str = fmt_inv(hdr["inv_num"])
            out.append(f"  ERROR INV#{inv_str}: EMPTY CUSTOMER NAME -- SKIPPED")
            error_count += 1
            # Skip item records belonging to this invoice
            for _ in range(hdr["item_count"]):
                if i < len(records) and records[i] and records[i][0] == "I":
                    i += 1
            continue

        # Validate: discount > 100%
        if hdr["disc_rate"] > Decimal(100):
            inv_str = fmt_inv(hdr["inv_num"])
            out.append(f"  ERROR INV#{inv_str}: DISCOUNT > 100% -- SKIPPED")
            error_count += 1
            for _ in range(hdr["item_count"]):
                if i < len(records) and records[i] and records[i][0] == "I":
                    i += 1
            continue

        # ── Valid invoice ─────────────────────────────────────────
        invoice_count += 1
        write_inv_header(hdr, out)

        subtotal = Decimal("0")
        item_lines: list[str] = []

        for _ in range(hdr["item_count"]):
            if i >= len(records):
                break
            rec = records[i]
            if rec and rec[0] == "H":
                # D2: a new header ends this block and is NOT consumed, so the
                # next invoice is processed normally. COBOL swallows it and bills
                # the next invoice's items here (a COBOL defect; not copied).
                break
            i += 1
            if not rec or rec[0] != "I":
                # D1: like COBOL 2000-PROCESS-INVOICE, any other record uses up
                # one item slot and is ignored; reading continues.
                continue
            item = parse_item(rec, i)
            line_total, contributed = process_item(item, item_lines)
            if contributed:
                subtotal += line_total

        out.extend(item_lines)

        # Overflow check
        if subtotal > Decimal("999999.99"):
            inv_str = fmt_inv(hdr["inv_num"])
            out.append(f"  OVERFLOW INV#{inv_str}: SUBTOTAL EXCEEDS MAX")
            error_count += 1
            invoice_count -= 1
            continue

        disc_amount, disc_subtotal, tax_amount, inv_total = compute_totals(
            subtotal, hdr["disc_rate"], hdr["tax_rate"]
        )
        grand_total += inv_total

        write_inv_footer(subtotal, disc_amount, disc_subtotal,
                         tax_amount, inv_total, out)

    write_report_footer(invoice_count, grand_total, error_count, out)
    return out


# ── File I/O ──────────────────────────────────────────────────────────────────

def run(input_path: str, output_path: str) -> None:
    """
    Read input_path, write report to output_path.
    Matches the file-level behaviour of invoice.exe.
    """
    with open(input_path, encoding="ascii", errors="replace") as f:
        # Strip trailing newlines/CR but keep 80-char content
        records = [line.rstrip("\r\n") for line in f]

    lines = process(records)

    with open(output_path, "w", encoding="ascii", errors="replace") as f:
        for line in lines:
            f.write(line + "\n")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python invoice.py <input.dat> <output.txt>")
        sys.exit(1)
    run(sys.argv[1], sys.argv[2])
