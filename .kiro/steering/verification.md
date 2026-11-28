# Verification Strategy

Three independent layers prove behavioral parity between COBOL and Python.

## Layer 1: Differential Testing
- Run both programs on identical input files.
- Diff outputs byte-for-byte.
- Pass condition: zero diff on all golden test cases.
- Tool: Python subprocess + difflib.
- Files: tests/test_differential.py

## Layer 2: Property-Based Testing
- Generate random valid and invalid invoice inputs.
- Assert mathematical invariants hold in Python output:
  - total = discounted_subtotal + tax (within 0.005)
  - discount_amount = subtotal × rate / 100 (within 0.005)
  - all amounts ≥ 0.00
  - error count in output matches invalid record count in input
- Tool: Python hypothesis library (or manual random if not available).
- Files: tests/test_property.py

## Layer 3: Mutation Testing
- Introduce deliberate arithmetic mutations into Python code.
- Verify that differential tests CATCH each mutation.
- Mutations: off-by-one in rounding, wrong operator (+/−), wrong rate field.
- This proves the test suite is sensitive, not just passing.
- Tool: manual mutation harness (no mutmut required).
- Files: tests/test_mutation.py

## Golden Output Protocol
- Golden files are captured from REAL GnuCOBOL execution, not hand-written.
- They are committed as-is and never edited manually.
- Re-capture only when the COBOL source changes intentionally.
- File naming: golden/output_<scenario>.txt
- Input naming: cobol/testdata/input_<scenario>.dat

## Acceptance Criteria
- Layer 1: 100% pass on basic, edge, invalid scenarios.
- Layer 2: All invariants hold on 1000 random inputs.
- Layer 3: All 5 canonical mutations are caught by Layer 1.

## Current verification layers (2026-11-15)
- Layer 1 differential (golden) — tests/test_differential.py
- Layer 2 properties — tests/test_property.py (Python-only invariants)
- Layer 3 mutations M1–M5 — tests/test_mutation.py; engine M1–M21 — mutations/run_mutations.py
- Layer 4 adversarial differential fuzzing vs real COBOL — fuzz/run_fuzz.py, tests/test_fuzz_smoke.py
- Layer 5 Phase A regression + Séance Trace API — tests/test_phaseA_corrections.py, tests/test_trace_api.py
- One command: `python scripts\verify_all.py` (scratch copy, one test file at a time, hashes checked).
- Independent auditor policy: a change is accepted only if the COBOL oracle, not the author, agrees.

## Causal proof and forensic verdicts (2026-11-22)

- A COBOL defect may be named as the cause of a difference only when counterfactual replay reproduces the
  real COBOL output byte for byte (`fuzz/counterfactual.py`). Input-shape rules alone are not proof.
- Forensic verdicts: FAITHFUL, APPROVED_DIVERGENCE (approved decision + proof), PORT_DEFECT; UNRESOLVED
  means a human must look and is never a pass.
- Legacy switches live only in `fuzz/legacy_switches.py`, run only in `fuzz/shadow_worker.py`
  (`python -I`, timeout), and never change `python/invoice.py`. Requests may name switch or mutant ids,
  never supply code.
- Financial impact shows only amounts read from both reports of the same run. No estimates.
