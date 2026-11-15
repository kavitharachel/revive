# Test report — 2026-11-15

All results below were produced by real runs on the build machine (Windows 11, Python 3.11.9,
GnuCOBOL 3.2.0). Each row names its evidence file. Generated report: `evidence/report.html`.

## 1. Regression (scratch copy, one file at a time)

Command: `python scripts\verify_all.py` → `evidence/test-results-20261115T065707Z.json`
(latest; the earlier run `test-results-20261115T060711Z.json` had 163 passed before the PY_REJECT test was added)

| File | Kind | Result |
|---|---|---|
| tests/test_differential.py | baseline (protected) | 12 passed |
| tests/test_property.py | baseline (protected) | 5 passed |
| tests/test_mutation.py | baseline (protected) | 10 passed |
| tests/test_server.py | baseline (protected) | 25 passed |
| tests/test_fuzz_smoke.py | Phase 2 (pins updated after Phase A, history kept) | 27 passed |
| tests/test_mutation_engine.py | Phase 2 + Phase A | 29 passed |
| tests/test_phaseA_corrections.py | Phase A, new | 23 passed |
| tests/test_trace_api.py | Phase 3, new | 33 passed |
| **Total** | | **164 passed, 0 failed, 0 skipped** |

### D2 evidence (run by name, 2026-11-15)

```
tests/test_phaseA_corrections.py::test_d2_python_resyncs_on_next_header PASSED
tests/test_phaseA_corrections.py::test_d2_cobol_behaviour_is_pinned PASSED
tests/test_fuzz_smoke.py::test_known_discrepancy_reproduces[D2-count-overrun-merges-invoices] PASSED
tests/test_mutation_engine.py::test_original_passes_contracts_and_m20_m21_fail_them PASSED
4 passed in 0.87s
```

Decision record: `docs/D2-DECISION.md`.

Protected files changed during the run: **none**.

## 2. End-to-end (real `server.py` process)

Command: `python scripts\e2e_check.py 7979` → `evidence/e2e-20261115T065729Z.json` — **14/14 PASS**
(same result as the earlier `e2e-20261115T060728Z.json`):
UI served, no parity claim, health, local CORS, form compare LIVE identical (21 lines), trace MATCH,
D4 trace FINANCIAL + rule, 57 counterexamples listed, every labelled one loads and re-runs live,
evidence ledger, signature demo (1.5 s), cross-origin POST refused (403), bad record 400,
path traversal 404. The UI JavaScript also passes `node --check`.
The page was **not** inspected in a real browser by the agent (no screenshots taken).

## 3. Differential fuzzing vs real COBOL (seed 2026, after Phase A)

| Run | Command | Matched | Verdicts | Evidence |
|---|---|---|---|---|
| Valid profile | `python fuzz\run_fuzz.py --profile valid --count 1000 --stop-on none` | 909/1000 | STRUCTURE 91 — **0 FINANCIAL** | `evidence/fuzz-valid-s2026-n1000-stop-none-r2.json` |
| Adversarial | `python fuzz\run_fuzz.py --profile adversarial --count 1000 --stop-on none` | 547/1000 | STRUCTURE 42, FINANCIAL 164, PY_REJECT 109, COBOL_FAIL 138, PY_CRASH 0, TEXT 0 | `evidence/fuzz-adversarial-s2026-n1000-stop-none-r3.json` |

Verdict meanings: **PY_REJECT** = Python deliberately refused input outside the unsigned PIC 9
contract (`RecordFormatError`, D7/D8). **PY_CRASH** = any other Python exception (a genuine defect).
Earlier evidence files (before this split) count refusals under PY_CRASH; they are kept as recorded.

### Accounting of all 1,000 cases per run (recorded inside each evidence file, key `accounting`)

| | Valid | Adversarial |
|---|---|---|
| Requested / executed / not executed | 1000 / 1000 / 0 | 1000 / 1000 / 0 |
| MATCH | 909 | 547 |
| Non-match | 91 | 453 |
| — explained by a register rule | 91 (all D5) | 453 (55 rule combinations) |
| — unexplained | **0** | **0** |
| Genuine Python crashes | **0** | **0** |
| Intended rejections (PY_REJECT) | 0 | 109 |
| Balanced (match + explained = executed) | yes | yes |

**The 909/1000 valid result:** every one of the 91 non-matching valid cases contains an invoice whose
subtotal exceeds 999,999.99 (`boundary_subtotal` strategy). COBOL then prints a footer with the previous
invoice's values (D5); Python prints only the OVERFLOW line. Grand totals and invoice counts agree, so
there is no money difference. 909 + 91 = 1,000.

Every non-MATCH case is listed with its rules in `failing_cases` (no cap; earlier runs kept only the
first 200). Before Phase A (2026-11-13) the adversarial run matched 469/1000 with 48 TEXT and 222 FINANCIAL.

Memory: runs paused 5–10 s when free RAM fell below 700 MB (lowest 585 MB valid, 616 MB adversarial;
every pause recorded under `memory_pauses`) and resumed. Durations 140.9 s and 117.1 s.

## 4. Mutation testing

Command: `python mutations\run_mutations.py --seed 2026 --valid 300 --adversarial 300 --tag phaseA`
→ `evidence/mutations-s2026-v300-a300-phaseA-r3.json` (98.5 s, completed)

Corpus: 435 cases where invoice.py == COBOL; 165 excluded for known differences; 61 of those
still agree on the report footer and are used as a footer-only oracle.

| Status | Mutants |
|---|---|
| KILLED by COBOL oracle (17) | M1–M15, M17, M19. M7 and M19 only by the footer oracle; M8 and M12 are missed by all golden files and caught by fuzzing (M12 became killable once D1 was fixed) |
| KILLED by contract checks only (2) | M20 (sign accepted), M21 (header consumed) |
| EQUIVALENT (2) | M16, M18 (written proofs in `mutations/catalog.py`) |
| SURVIVED / INVALID / UNEXECUTED | 0 / 0 / 0 |

**Score: 19/19 = 100 %** (killed / non-equivalent). **COBOL-oracle-only: 17/19 = 89.5 %.**
Phase 2 score for comparison: 14/17 = 82.4 % (M7, M12, M19 survived).

Two earlier attempts on 2026-11-15 were stopped by the memory guard and are kept as evidence:
`mutations-s2026-v300-a300-phaseA.json` and `-r2.json` (all UNEXECUTED).

## 5. Signature demonstration

Command: `python fuzz\demo.py` → `evidence/demo-signature-s2026.json`

1. M8 (`>` → `>=` in the overflow guard) passes all 4 golden files.
2. Seeded valid case 0 is run against COBOL.
3. FINANCIAL difference found.
4. Shrunk 6 → 2 records in 12 oracle runs (subtotal 3 × 333,333.33 = 999,999.99).
5. Grand total COBOL 1,156,068.82 vs flawed 0.00; invoice count 1 vs 0.
6. Corrected invoice.py: 4/4 golden, counterexample matches COBOL.

## 6. Integrity

- Nov 13 baseline manifest (36 files): 27 unchanged; 9 changed, all intended
  (`python/invoice.py`, `server.py`, `ui/seance.html`, `README.md`, 3 steering files,
  `tasks.md`, `auto-verify.json`). `cobol/*`, `golden/*`, test data and the 4 baseline tests unchanged.
- invoice.py backup: `backups/invoice.py.2026-11-15.pre-phaseA.bak` (SHA-256 DCE78070…5C05, verified).

## 7. Limitations

- Bounded, seeded sampling; not a proof of equivalence.
- D2–D6 remain intentional differences; D3 has no COBOL reference.
- 5,000-case runs were not attempted (memory headroom ~0.6–0.9 GB).
- Kiro hook execution not observed (Kiro IDE not installed).
- Browser rendering not visually verified by the agent.
