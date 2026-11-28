> **Correction (2026-11-22).** This is the original Phase 1 spec (2026-11-09). Parts of it were written
> before the compiled COBOL program was run and are **wrong**; they are kept unchanged below as history.
> Verified behaviour (see `.kiro/steering/cobol-rules.md`, "Verified behaviour"):
> - `ROUNDED` behaves as **HALF_UP**, not NEAREST-EVEN / banker's rounding (golden `output_rounding.txt`).
> - Records carry an `H` / `I` type byte in column 1; amounts are parsed with `FUNCTION NUMVAL`.
> - Unit price is `PIC 9(6)V99`, line total and subtotal `PIC 9(8)V99` with no ON SIZE ERROR (D4).
> - Known COBOL defects D2–D6 are deliberately not copied (`docs/CHANGES-phaseA.md`, `docs/D2-DECISION.md`).
>
> Current specs, one folder per feature: `.kiro/specs/counterfactual-replay/`,
> `.kiro/specs/forensic-case-file/`, `.kiro/specs/evidence-selection-fix/`.

# Design: REVIVE Invoice Processor

## Architecture

```
Input (.dat) --> [COBOL invoice.cob] --> Report (.txt)   [Golden capture]
Input (.dat) --> [Python invoice.py] --> Report (.txt)   [Phase 2]
                                              |
                               [Differential test: diff both outputs]
                               [Property test: assert invariants on Python]
                               [Mutation test: mutations caught by diff test]
```

## COBOL Program Structure

### Data Division
```
FD  INPUT-FILE        PIC fixed-width 80-char records
FD  REPORT-FILE       PIC sequential text output

01  INVOICE-RECORD
    05  IR-INVOICE-NUM    PIC 9(6)
    05  IR-CUSTOMER       PIC X(30)
    05  IR-ITEM-COUNT     PIC 9(2)
    05  IR-DISCOUNT-RATE  PIC 99V99
    05  IR-TAX-RATE       PIC 99V99
    05  FILLER            PIC X(34)

01  ITEM-RECORD
    05  IT-DESCRIPTION    PIC X(20)
    05  IT-QUANTITY       PIC 9(4)
    05  IT-UNIT-PRICE     PIC 9(6)V99
    05  FILLER            PIC X(46)
```

### Procedure Division Flow
1. OPEN files
2. READ-INVOICE loop:
   a. Validate invoice header (customer name, discount rate)
   b. READ-ITEMS loop (IR-ITEM-COUNT iterations):
      - Validate item (quantity, unit price)
      - Compute line total: qty × price ROUNDED
      - Accumulate invoice subtotal
   c. Apply discount: subtotal × (1 - rate/100) ROUNDED
   d. Apply tax: discounted × (rate/100) ROUNDED
   e. Check overflow
   f. Write invoice block to report
3. Write grand total footer
4. CLOSE files

### Rounding
COMPUTE line-total ROUNDED = IT-QUANTITY * IT-UNIT-PRICE
Uses GnuCOBOL default NEAREST-EVEN rounding.

## Python Port Design (Phase 2)
- One module: python/invoice.py
- One function per COBOL paragraph
- Uses Python decimal.Decimal with ROUND_HALF_EVEN
- Output formatted to match COBOL report exactly (column widths, spacing)
- No classes required; functional style matches COBOL paragraph structure

## Verification Design
See verification.md for full protocol.
Layer 1 is the primary gate; Layers 2 and 3 provide depth.

## File Formats

### Input Record (80 chars, invoice header)
```
Pos  1- 6  Invoice number (digits)
Pos  7-36  Customer name (spaces padded)
Pos 37-38  Item count (digits)
Pos 39-42  Discount rate (digits, implied decimal: 99.99)
Pos 43-46  Tax rate (digits, implied decimal: 99.99)
Pos 47-80  Filler (spaces)
```

### Input Record (80 chars, line item)
```
Pos  1-20  Item description
Pos 21-24  Quantity (digits)
Pos 25-32  Unit price (digits, implied decimal: 999999.99)
Pos 33-80  Filler (spaces)
```

### Record Type Indicator
- Invoice header records: position 1-6 are all digits, position 7 is alpha
- Item records: position 1-20 starts with alpha character
- End of invoice: blank record (all spaces) or next invoice header

## Phase 4.1: Real Execution Backend

```
Browser (seance.html)
  │
  ├── probeBackend() → GET /health
  │     ↳ {status, cobol: bool, python: bool}
  │
  └── runSeance() → POST /api/compare
        ↳ {inv_num, customer, disc_pct, tax_pct, items[]}
              │
        server.py (127.0.0.1:7878, stdlib only)
              │
        validate_invoice() → 400 on bad input
        build_records()    → fixed-width COBOL records
              │
        ┌─────┴──────────────────────┐
        │                            │
  run_cobol()                 run_python()
  subprocess (no shell=True)  importlib fresh load
  tmpdir + DLL copy            invoice.process()
  10s timeout                  10s concept timeout
        │                            │
        └─────────────┬──────────────┘
                diff_outputs()
                      │
        {mode:"LIVE LOCAL EXECUTION",
         cobol:{output,error,lines},
         python:{output,error,lines},
         diff:{identical,mismatches,diff_lines},
         records:[]}   ← raw COBOL input for transparency
```

### Safety properties
- Binds to 127.0.0.1 only
- No shell=True anywhere
- 64 KB request cap
- 10s COBOL subprocess timeout
- tmpdir created fresh per request, deleted in finally block
- All paths via os.path.join, never string concatenation
- Input validated before any file I/O
