# REVIVE discrepancy register (Phase 2, 2026-11-13)

All entries were **observed** by running the compiled GnuCOBOL 3.2.0 binary and
`python/invoice.py` on identical input (`fuzz/oracle.py`). No source file was
changed. Every entry is pinned by `tests/test_fuzz_smoke.py::test_known_discrepancy_reproduces`.

Replay any entry: `python fuzz\replay.py evidence\counterexamples\<file>.dat`
(full outputs are printed; fuzz-found entries also have a `.json` with both outputs).

Classes: **PORT** = Python deviates from COBOL; **COBOL-DEFECT** = the reference
itself is wrong; **BOTH** = both wrong in different ways; **UNSUPPORTED** = input
outside the record contract; **COSMETIC** = text only.

| ID | Trigger | COBOL (reference) | Python port | Money impact (shrunk case) | Class | Recommendation |
|---|---|---|---|---|---|---|
| D1 | Blank / unknown record inside a declared item block | Treats it as an empty item slot, keeps reading items | `break` at `invoice.py:302`; later items never billed | GRAND 37.51 vs 16.08 (Python **-21.43**); smoke case 1.24 vs 0.00 | PORT | **Preserve legacy**: count the slot and continue, as COBOL does. Human review because of D2. |
| D2 | Header promises more items than follow; next invoice header arrives | Swallows the next header as an item slot and bills its items to the **previous customer** | Consumes the next header and drops that invoice entirely | GRAND 64.35 (one merged invoice) vs 10.72 | BOTH | **Flag for human review.** Correct behaviour should be an error plus resync. Copy neither. |
| D3 | Header promises more items than exist before end of file | **Crashes**: `libcob: READ after unsuccessful READ/START (status = 46)`, exit 1, partial report | Completes the report | No reference output exists | COBOL-DEFECT | **Correct the defect** (COBOL side, out of scope). Keep Python. No oracle for this input. |
| D4 | Line total of 100,000,000.00 or more (`PIC 9(8)V99`, no ON SIZE ERROR) | **Silent high-order truncation**: 1000 x 100000.01 = 100,000,010.00 is billed as **10.00** | Flags OVERFLOW and bills nothing | COBOL under-bills by 100,000,000.00 | COBOL-DEFECT | **Correct the defect. Never copy into Python.** Highest severity. |
| D4b | Line total 10,000,000.00 to 99,999,999.99 | Prints 7 integer digits (`ZZZZZZ9.99`); invoice overflows anyway | Prints the full value | Display only; totals equal | COBOL-DEFECT | Correct (report display). |
| D5 | Any invoice that overflows | Prints OVERFLOW **and then a footer** carrying the **previous invoice's** discount, after-discount and tax, with TOTAL 0.00 | Prints OVERFLOW only | Grand total equal (99.00); report misleading | COBOL-DEFECT | **Correct the defect**, or flag for human review if the report layout is contractual. Blocks mutants M7 and M19. |
| D6 | Grand total of 10,000,000.00 or more | Stored in `9(10)V99` but printed via `ZZZZZZ9.99`, so the leading digit is dropped | Prints the true value | Report understates by **10,000,000.00** (1,999,399.88 vs 11,999,399.88) | COBOL-DEFECT | **Correct the defect.** Python is right. |
| D7 | Non-digits in a numeric field (`"1 2"`, `"AB"`) | `FUNCTION NUMVAL` is lenient (`"1 2"` -> 12, a 0.12% tax) | `ValueError` crash, no report | No Python output | UNSUPPORTED | **Human review.** Recommend explicit validation errors in Python rather than emulating NUMVAL quirks. |
| D8 | Minus sign in a numeric field (`"    -500"`) | Sign dropped (moved to unsigned field): price 5.00 | Negative price: line -80.00 | GRAND 87.67 vs **-87.67** | UNSUPPORTED (both wrong) | **Reject negative input** in Python. Flag the COBOL sign loss. |
| D9 | Leading spaces in customer or description | `FUNCTION TRIM` strips them | `rstrip` keeps them | None | COSMETIC | **Preserve legacy**: use full trim. |

## Where the port agrees

- 1,000 seeded valid-range batches (`--profile valid`): **0 money differences**.
  All 91 non-matching batches contain an overflowed invoice (D5 only).
- Targeted strategies with 20/20 MATCH: valid_random, halfcent_disc, halfcent_tax,
  zero_qty, zero_price, empty_customer_recovery, count_less, zero_count, short_record.

## Not applicable (absent from invoice.cob)

COMP-3 packed decimal, signed `PIC S` fields, `ON SIZE ERROR`.

## Limits

Bounded seeded sampling. Agreement is shown only for the executed cases and is
not proof of equivalence for all inputs.

## Phase A update (2026-11-15) — decisions applied

The table above is the Phase 2 record and is kept unchanged. Python changes are in
`docs/CHANGES-phaseA.md` (backup `backups/invoice.py.2026-11-15.pre-phaseA.bak`).

| ID | Final class | Python now | Live re-check of pinned counterexample |
|---|---|---|---|
| D1 | Python defect | Fixed: non-item record uses an item slot, like COBOL | blank_or_unknown: MATCH |
| D2 | COBOL limitation (human review) | Header ends the block and is not consumed; next invoice processed | count_more: still FINANCIAL (by design). `cx-adversarial-s2026-i2` now differs only by D2 (STRUCTURE) |
| D3 | COBOL limitation | Unchanged (Python completes; COBOL crashes) | COBOL_FAIL |
| D4, D4b | COBOL limitation | Unchanged (Python flags OVERFLOW) | FINANCIAL |
| D5 | COBOL limitation | Unchanged (no stale footer) | STRUCTURE |
| D6 | COBOL limitation | Unchanged (true grand total printed) | FINANCIAL |
| D7 | Input-domain mismatch | Refused with `RecordFormatError` (record + field named) | PY_CRASH (RecordFormatError) |
| D8 | Input-domain mismatch | Sign refused with `RecordFormatError`; no negative billing | PY_CRASH (RecordFormatError) |
| D9 | Python defect | Fixed: full trim, like `FUNCTION TRIM` | MATCH |

Note: `cx-wide_line_total-s2026-i0` demonstrates D4 + D4b + D5 together
(4254 x 946,813.71 = 4,027,745,522.34; COBOL keeps 27,745,522.34 and prints 7745522.34).

## Verdict label change (2026-11-15, evidence cleanup)

`RecordFormatError` refusals (D7, D8) are now reported as **PY_REJECT** (intended input
validation). **PY_CRASH** is reserved for any other Python exception (a genuine defect).
Earlier evidence files and the table above use PY_CRASH for these refusals; they are kept as recorded.
Latest runs: `fuzz-valid-s2026-n1000-stop-none-r2.json` and `fuzz-adversarial-s2026-n1000-stop-none-r3.json`
— 0 genuine Python crashes, 109 intended rejections, 0 unexplained differences across 2,000 cases.
D2 is documented as an intentional Python correctness improvement in `docs/D2-DECISION.md`.
