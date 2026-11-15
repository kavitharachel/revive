# D2 — intentional Python correctness improvement

**Status:** intentional difference from COBOL. Kept. No implementation change in this cleanup:
no test shows a defect in the Phase A behaviour.

## Trigger

An invoice header declares more items than follow, and the next invoice header arrives inside
that item block.

Fixed input used by the tests (`mutations/contracts.py: D2_RECS`):

```
H000003FIRST                         0300000000     <- declares 3 items
IA                   000100000100                   <- 1 x 1.00
H000004SECOND                        0100000000     <- next invoice, declares 1 item
IB                   000100000200                   <- 1 x 2.00
IC                   000100000300                   <- 1 x 3.00 (outside any declared block)
```

## Three behaviours, all observed

| Implementation | Invoices | Item B billed to | Grand total | Evidence |
|---|---|---|---|---|
| COBOL (oracle) | 1 (`000004` swallowed) | FIRST | 3.00 | live run, `test_d2_cobol_behaviour_is_pinned` |
| Python before Phase A | 1 (`000004` **lost**) | nobody | **1.00** | backup `backups/invoice.py.2026-11-15.pre-phaseA.bak`, Python-only run 2026-11-15 |
| Python now | 2 | SECOND | 3.00 | `test_d2_python_resyncs_on_next_header`, contract `c_d2_resync` |

Why COBOL behaves this way: `invoice.cob:137-146` reads `WS-ITEM-COUNT` records and only
processes those with `WS-RTYPE = "I"`; the header record is read as an item slot and dropped,
so the next invoice's items are billed to the previous customer.

## Why this is a correctness improvement, not a port error

1. **Money goes to the right customer.** COBOL bills SECOND's item to FIRST — a misattribution.
2. **No invoice disappears.** The old port dropped invoice 000004 and under-reported by 2.00.
3. **It follows the written design.** `.kiro/specs/design.md`: "End of invoice: … next invoice header".
4. **It copies neither defect**, as recorded in the Phase 2 register ("Human review; copy neither").

## Test evidence

| Test | What it proves |
|---|---|
| `tests/test_phaseA_corrections.py::test_d2_python_resyncs_on_next_header` | Python reports both invoices; `GRAND TOTAL (   2 invoices):       3.00` |
| `tests/test_phaseA_corrections.py::test_d2_cobol_behaviour_is_pinned` | Live COBOL still swallows `000004`, bills B to FIRST, `GRAND TOTAL (   1 invoices):       3.00` |
| `tests/test_fuzz_smoke.py::test_known_discrepancy_reproduces[D2-count-overrun-merges-invoices]` | Fuzz-found counterexample still differs (FINANCIAL) — the difference is deliberate and pinned |
| `tests/test_mutation_engine.py::test_original_passes_contracts_and_m20_m21_fail_them` | Mutant M21 (old "consume the header" behaviour) fails the D2 contract |
| `mutations/run_mutations.py` (M21) | M21 KILLED by contract `c_d2_resync` |

Results of these tests are listed in `docs/TEST-REPORT.md` (section D2 evidence).

## Residual issues for human review (not fixed — no spec defines them)

- Neither program warns that FIRST received fewer items than declared (1 of 3).
- Item C, outside any declared block, is silently ignored by both programs.
- Whether to add a warning line is a business/report-format decision. Adding one would change the
  report layout, so it was not done.
