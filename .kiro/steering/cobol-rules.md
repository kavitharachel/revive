# COBOL Behavior Preservation Rules

These rules define what "behavioral parity" means for the Python port.
Any deviation from these rules is a verification failure.

## Arithmetic
- All monetary calculations use COBOL ROUNDED MODE NEAREST-EVEN (banker's rounding).
- Intermediate values are computed at full precision; rounding occurs only at output.
- Unit price × quantity → rounded to 4 decimal places before discount.
- Discount applied to rounded subtotal → rounded to 2 decimal places.
- Tax applied to discounted subtotal → rounded to 2 decimal places.
- Final total = discounted subtotal + tax, no further rounding.

## Field Formats
- Amounts: PIC 9(6)V99 — max 999999.99, always 2 decimal places in output.
- Quantities: PIC 9(4) — integer only, max 9999.
- Discount rate: PIC 99V99 — percentage with 2 decimal places, max 99.99%.
- Tax rate: PIC 99V99 — percentage with 2 decimal places, 0.00–99.99%.
- Customer name: PIC X(30) — left-justified, space-padded.
- Invoice number: PIC 9(6) — zero-padded 6-digit integer.

## Error Handling
- Discount > 100%: write ERROR line, skip invoice, continue processing.
- Quantity = 0: write WARNING line, skip line item, continue invoice.
- Negative unit price: write ERROR line, skip line item, continue invoice.
- Total > 999999.99 (overflow): write OVERFLOW ERROR, skip invoice.
- Empty customer name (all spaces): write ERROR line, skip invoice.

## Output Format
- Report header: printed once at top.
- Per-invoice block: invoice number, customer name, line items, subtotal, discount, tax, total.
- Error/warning lines: immediately after the affected invoice or line item.
- Report footer: grand total of all valid invoices, count of errors.
- Line width: exactly 80 characters.
- Decimal separator: period (.).
- Thousands separator: none.

## Determinism
- Output is fully deterministic for a given input.
- No timestamps, no random values, no locale-dependent formatting.
- Processing order matches input record order exactly.

## Verified behaviour (2026-11-15) — supersedes conflicting lines above

Observed by running the compiled GnuCOBOL 3.2.0 binary (see `evidence/`):
- `ROUNDED` behaves as ROUND_HALF_UP, not NEAREST-EVEN (golden/output_rounding.txt).
- Rounding happens at each `COMPUTE ... ROUNDED` to 2 decimals; there is no 4-decimal step.
- Money fields are `PIC 9(8)V99` with no ON SIZE ERROR: high digits are silently lost (D4).
- Inputs are unsigned `PIC 9`. There is no negative-price error line in invoice.cob; a sign is dropped by NUMVAL (D8).
- The overflow test is on the invoice SUBTOTAL (`> 999999.99`, invoice.cob:253).

## Financial precision rules for the Python port (Phase A)
- Use `decimal.Decimal` only; never float for money.
- The compiled COBOL binary is the oracle. Never accept an expected value written by hand or by an AI.
- Do not copy a COBOL defect that loses or misattributes money (D2, D4, D5, D6). Document it instead.
- Refuse numeric fields outside unsigned PIC 9 (`RecordFormatError`) rather than guess (D7, D8).
- Any change to `python/invoice.py` needs a backup, a written decision and a regression test first.
