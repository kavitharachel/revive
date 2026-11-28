# Implementation Plan — Interactive Forensic Case File

Depends on `counterfactual-replay` tasks 1–3.

- [x] 1. Case file builder
  - Done: fuzz/casefile.py. (2026-11-22)
  - `fuzz/casefile.py`: `build_case_file(records, port, label)`, `forensic_verdict`, `financial_impact`,
    APPROVED table, provenance hashes, `save_bundle` (no overwrite)
  - _Requirements: 1.1, 1.3, 2.1–2.7, 3.1–3.3, 4.1, 4.2_

- [x] 2. Verifier
  - Done: scripts/verify_verdict.py (exit 0 / 1 / 2). (2026-11-22)
  - `scripts/verify_verdict.py <bundle>`: hash check, live re-run, compare, exit code
  - _Requirements: 5.2, 5.3_

- [x] 3. API
  - Done: POST /api/casefile, GET /api/ports. (2026-11-22)
  - `POST /api/casefile` in `server.py` (record + port validation, local origin, single-run lock)
  - _Requirements: 1.2, 1.3, 6.3_

- [x] 4. UI
  - Done: "Forensic Case File" panel in ui/seance.html (node --check OK; not viewed in a browser). (2026-11-22)
  - "Forensic Case File" section in `ui/seance.html`: pickers, verdict banner, proof, causal table, deltas,
    impact, provenance, evidence chain, download bundle
  - _Requirements: 6.1, 6.2, 4.1_

- [x] 5. Tests
  - Done: tests/test_casefile.py, 30 passed; e2e 19/19. (2026-11-22)
  - `tests/test_casefile.py`: verdict rows (synthetic), live FAITHFUL / APPROVED_DIVERGENCE (PROVEN, NO_ORACLE,
    refusal) / PORT_DEFECT, financial impact observed-only, bundle round trip and tamper, API 400/403
  - Extend `scripts/e2e_check.py` with a case file call
  - _Requirements: all_

- [x] 6. Saved bundles and docs
  - Done: 12 bundles in evidence/casefiles/, 12/12 REPRODUCED; docs updated. (2026-11-22)
  - Save bundles for the pinned cases under `evidence/casefiles/`, verify each with `verify_verdict.py`
  - Update README, DEMO-SCRIPT, TEST-REPORT, ARCHITECTURE, SUBMISSION
  - _Requirements: 5.1_
