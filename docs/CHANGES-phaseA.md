# Phase A — Python corrections (2026-11-15)

Backup: `backups/invoice.py.2026-11-15.pre-phaseA.bak`
SHA-256 (pre-change): `DCE78070C4B2572F1B66642A1AC50C1647A621D7080E85466ED317ADB58D5C05`

Protected and **not** changed: `cobol/invoice.cob`, `cobol/invoice.exe`,
`golden/*`, `cobol/testdata/*`, `tests/test_differential.py`,
`tests/test_property.py`, `tests/test_mutation.py`, `tests/test_server.py`.

The compiled COBOL binary stays the oracle. No expected value was written by
hand or by an AI; every new expectation is checked against a live COBOL run
or is a Python-only rule backed by the record contract.

## Decision per discrepancy

| ID | Final class | Python change | Basis |
|---|---|---|---|
| D1 | **Python defect** | A non-`H` record inside an item block now uses up one item slot and processing continues. | `invoice.cob` 2000 loop: `IF WS-RTYPE = "I" PERFORM 3000`; other records are read and ignored. Deterministic, no money is lost. Probe 2026-11-15 (blank and empty records) confirms. |
| D2 | **COBOL limitation** (human review) | An `H` record inside an item block ends the block and is **not** consumed; the next invoice is processed normally. | COBOL swallows the header and bills the next invoice's items to the previous customer. The old Python consumed and dropped the header (an invoice disappeared). `design.md` "End of invoice: … next invoice header" supports resync. Python copies neither defect. Still differs from COBOL by design. Full record: `docs/D2-DECISION.md`. |
| D3 | **COBOL limitation** | None. | COBOL reads past EOF and crashes (status 46). Python finishes the report. No oracle exists for this input. |
| D4 / D4b | **COBOL limitation** | None. | `PIC 9(8)V99` silently drops high digits (100,000,010.00 billed as 10.00). Python flags OVERFLOW. Never copy. |
| D5 | **COBOL limitation** | None. | COBOL performs 4100-WRITE-INV-FOOTER after an overflow exit from 4000, printing the previous invoice's discount and tax. Grand totals agree. |
| D6 | **COBOL limitation** | None. | Grand total `9(10)V99` printed through `ZZZZZZ9.99`; the leading digit is lost. |
| D7 | **Input-domain mismatch** | Non-digit numeric fields raise `RecordFormatError` (a `ValueError`) naming the record number and field, instead of a bare `int()` error. | Fields are `PIC 9`. COBOL `NUMVAL` guesses (`"1 2"` → 12). Guessing money values is unsafe, so Python refuses the input. |
| D8 | **Input-domain mismatch** | A sign (`-` or `+`) in a numeric field raises `RecordFormatError`. | Fields are unsigned `PIC 9`. Old Python billed **negative** money (-87.67). `cobol-rules.md` lists negative price as an error condition. |
| D9 | **Python defect** | Customer and description use full trim (`strip()`), like `FUNCTION TRIM`. | `invoice.cob` lines 196, 229, 244. Probe confirms leading spaces are removed. |

## Expected effect on the pinned counterexamples

| Counterexample | Before | After (expected) |
|---|---|---|
| D1 ×2 | FINANCIAL | MATCH |
| D2 | FINANCIAL | still differs (COBOL defect kept out of Python) |
| D3, D4, D4b, D5, D6 | unchanged | unchanged |
| D7 | PY_CRASH | PY_REJECT (`RecordFormatError`; intended refusal) |
| D8 | FINANCIAL | PY_REJECT (`RecordFormatError`: negative input refused) |
| D9 | TEXT | MATCH |

Actual results are recorded in `docs/TEST-REPORT.md`.
