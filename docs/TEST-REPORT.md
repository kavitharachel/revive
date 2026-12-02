# Test report — updated 2026-11-22

All results below were produced by real runs on the build machine (Windows 11, Python 3.11.9,
GnuCOBOL 3.2.0). Each row names its evidence file. Generated report: `evidence/report.html`.
Sections 1–7 are the 2026-11-15 record (kept). **Section 8 is the 2026-11-22 run** after the B1/B2 fixes,
Counterfactual Replay and the Forensic Case File. `python/invoice.py` is unchanged since 2026-11-15
(SHA-256 `8d8dc332…bf39a3`), so earlier fuzz and mutation evidence still describes the current port.

## 8. 2026-11-22 run

### 8.1 Regression (scratch copy, one file at a time)

`python scripts\verify_all.py` → `evidence/test-results-20261122T025612Z.json` — **230 passed, 0 failed,
0 skipped**; protected files changed: none.

| File | Result |
|---|---|
| 4 baseline files (protected) | 12 + 5 + 10 + 25 passed |
| test_fuzz_smoke / test_mutation_engine / test_phaseA_corrections / test_trace_api | 27 + 29 + 23 + 33 passed |
| tests/test_evidence_select.py (new, B1) | 7 passed |
| tests/test_counterfactual.py (new) | 29 passed |
| tests/test_casefile.py (new) | 30 passed |

An earlier run in the same session (`test-results-20261122T025405Z.json`) had **1 failure**:
`test_evidence_select` named one exact fuzz file, and the fresh fuzz reruns had added newer ones. The test
was changed to compute the expected file from the rule (current `invoice.py` hash, highest revision). No
product code changed between the two runs.

### 8.2 B1 — stale mutation score on a fresh clone

Reproduced: the `server.py` of commit `2fbb263`, given a copy of `evidence/` with equal mtimes and the
Phase-2 file newest, selected `mutations-s2026-v300-a300.json` → **82.4 %**. The fixed code on the same
copy selected `mutations-s2026-v300-a300-phaseA-r3.json` → **100.0 %**. The e2e ledger check now reports
"mutation score 100.0%".

### 8.3 B2 — Windows console

With `PYTHONIOENCODING` and `PYTHONUTF8` removed and output redirected (stdout encoding `cp1252`):
control `print('→')` → `UnicodeEncodeError`, exit 1. `python scripts\e2e_check.py 7979` → **19/19 PASS**,
exit 0 (`evidence/e2e-20261122T025627Z.json`).

### 8.4 End-to-end (real `server.py` process)

`evidence/e2e-20261122T025415Z.json` and `e2e-20261122T025627Z.json` — **19/19 PASS** each (14 earlier
checks + Forensic Case File panel, `/api/ports`, D4 case file APPROVED_DIVERGENCE/PROVEN cause D4, M8 case
file PORT_DEFECT, ledger includes the counterfactual audits). UI JavaScript passes `node --check`.
The page was not opened in a real browser by the agent.

### 8.5 Differential fuzzing (rerun, seed 2026)

| Run | Matched | Verdicts | Accounting | Evidence |
|---|---|---|---|---|
| valid | 909/1000 | STRUCTURE 91 | balanced, 0 unexplained, 0 crashes | `fuzz-valid-s2026-n1000-stop-none-r3.json` |
| adversarial | 547/1000 | STRUCTURE 42, FINANCIAL 164, PY_REJECT 109, COBOL_FAIL 138 | balanced, 0 unexplained, 0 crashes | `fuzz-adversarial-s2026-n1000-stop-none-r4.json` |

Identical to the 2026-11-15 runs. `run_fuzz.py` exits 1 when any non-match exists (by design).

### 8.6 Counterfactual audit — causal proof for every case

`python scripts\counterfactual_audit.py --profile <p> --count 1000`

| | Valid (`counterfactual-valid-s2026-n1000-r2.json`) | Adversarial (`counterfactual-adversarial-s2026-n1000-r2.json`) |
|---|---|---|
| FAITHFUL | 909 | 547 |
| APPROVED_DIVERGENCE | 91 | 453 |
| PORT_DEFECT | **0** | **0** |
| UNRESOLVED | **0** | **0** |
| — PROVEN (byte-exact) | 91 | 300 |
| — PARTIAL_PROVEN (COBOL stopped; every written line reproduced) | 0 | 89 |
| — NO_ORACLE (D3; port starts with COBOL's partial report, or none written) | 0 | 49 |
| — REFUSAL_ONLY (D7/D8 refused; NUMVAL emulation did not reproduce COBOL) | 0 | 15 |
| Causes | D5 ×91 | D6 51, D2 48, D4b+D5 47, D5 45, D8 38, D7 35, D4+D5 7, … (18 combinations) |
| Accounting | 1000/1000 balanced | 1000/1000 balanced |
| Duration / lowest free RAM | 223.5 s / 648 MB (1 pause) | 117.2 s / 965 MB |

What this adds over "0 unexplained" (input-shape): in 300 PROVEN adversarial cases the cause was among the
rules the input explainer named, but in **67** cases the explainer also named rules that did **not** cause
anything (e.g. D4 flagged where only the printed width, D4b, mattered). A first run of the same audits
(`counterfactual-*-s2026-n1000.json`, before the final logic) gave the same verdict counts.

### 8.7 Negative control — seeded bugs are not explained away

`python scripts\counterfactual_negative_control.py --count 300` →
`evidence/counterfactual-negative-control-s2026-n300-r3.json`

* **17 of 21** catalogue mutants judged PORT_DEFECT on 300 adversarial cases. Not caught: M16 and M18
  (expected equivalent, written proofs in `mutations/catalog.py`), M19 and M21 (UNRESOLVED: they edit the
  lines the STALE_FOOTER / MERGE_ON_HEADER switches patch, so no conclusion is drawn).
* **959** PORT_DEFECT cases contained a register rule in the input, so the earlier input-only explainer
  would have counted them as "explained" (defect B3). Counterfactual replay did not.
* Run 1 (`…-n300.json`) had a logic flaw: when a switch could not be applied it reported PORT_DEFECT
  (M16, a proven-equivalent mutant, showed 31). Fixed (`SHADOW_INVALID` → UNRESOLVED) and kept as evidence.
  Run 2 (`…-n300-r2.json`) was made before a final refinement of partial-report handling; run 3 is final.

### 8.8 Forensic Case File bundles

12 bundles in `evidence/casefiles/`; each re-checked with `python scripts\verify_verdict.py <bundle>` →
**12/12 REPRODUCED** (verdict, proof, cause, COBOL and port output SHA-256, port source SHA-256).

| Case | Port | Verdict | Proof / cause |
|---|---|---|---|
| input_basic, cx-leading_space_text | canonical | FAITHFUL | — |
| cx-count_more | canonical | APPROVED_DIVERGENCE | PROVEN D2 |
| manual-d4-line-total-wraps | canonical | APPROVED_DIVERGENCE | PROVEN D4 (COBOL 10.00 vs port 0.00 grand total) |
| manual-d5-overflow-stale-footer | canonical | APPROVED_DIVERGENCE | PROVEN D5 |
| cx-wide_grand_total | canonical | APPROVED_DIVERGENCE | PROVEN D6 (COBOL prints 1999399.88; port 11999399.88) |
| cx-adversarial-i0-py_reject / cx-junk_numeric-i19 | canonical | APPROVED_DIVERGENCE | PROVEN D7 / D8 |
| cx-junk_numeric-i8-cobol_fail | canonical | APPROVED_DIVERGENCE | PARTIAL_PROVEN D8 |
| cx-truncated_eof | canonical | APPROVED_DIVERGENCE | NO_ORACLE (D3; prefix agrees) |
| mut-M8 | M8 | PORT_DEFECT | NOT_REPRODUCED (grand total COBOL 1156068.82 vs 0.00) |
| manual-d5-overflow-stale-footer | M2 | PORT_DEFECT | NOT_REPRODUCED — a real bug inside a D5 case |

### 8.9 Kiro hook check

`python scripts\hook_verify.py` run **manually by the agent** twice → 6/6 PASS each
(`evidence/hook-runs/hook-20261122T024022Z-manual-agent-check.json`,
`hook-20261122T025417Z-manual-agent-final.json`). The Kiro IDE is not installed: the hook was **not**
observed firing.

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


## 9. 2026-12-02 final gate (Command Center, repair audit, K6 hold-out, real browser)

Machine: Windows, Python 3.11.9, GnuCOBOL 3.2, Node, Microsoft Edge. One heavy process at a time. Full table: `docs/FINAL-GATE-2026-12-02.md`.

| Command | Result | Evidence |
|---|---|---|
| `python -m pytest -q tests --ignore=tests/test_differential.py` | **557 passed, 14 skipped, 0 failed** (138.9 s) | terminal log; skips explained in the gate doc |
| `python scripts\verify_all.py` (scratch copy, original files incl. `test_differential.py`) | 230 passed, 0 failed, protected files unchanged | `evidence/test-results-20261202T131930Z.json` |
| `python scripts\e2e_check.py` | 26 of 26 | `evidence/e2e-20261202T132015Z.json` |
| `REVIVE_ACCEPT_HEAVY=1 pytest tests/acceptance/test_s2_copilot_mcp.py` | 14 passed (real card 15, PORT_DEFECT) | `evidence/challenge-results-mcp-20261202T131159Z-card-15-s2026-cobol-python.json` |
| `python scripts\browser_check.py --live` | 33 of 33 (Edge via DevTools protocol, real clicks and keys, 360 px, offline and slow network, one live card) | `evidence/browser-check-20261202T132312Z.json` |
| `python scripts\k6_holdout_experiment.py` (both pairs, seeds 2026, 7, 11) | 45 hold-out runs, 28 caught with and without the rule, 0 gained, 0 control false alarms | `evidence/k6-holdout-summary-20261202T123252Z.json` |
| `python scripts\repair_audit.py` (new seed 13) | 12 of 12 reproducible and reverified; 9 identical, 2 text-only variants, 1 behaves differently | `evidence/repair-audit-20261202T124207Z.json` |
| `python scripts\challenge_all.py --pair js-python` | same outcome as the 2026-11-28 run: 14 correct, 1 held (JM3), 1 missed (JM12) | `evidence/challenge-results-js-python-20261202T131337Z.json` |

New test files in this gate: `test_repair.py` (21), `test_repair_audit.py` (6), `test_k6_experiment.py`, `test_k6_holdout.py`, `test_guard_fixture.py`, `test_browser_check_evidence.py`, and additions to `test_copilot_fallback.py` and `test_assurance.py`.
