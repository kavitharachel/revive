# Implementation Plan — Counterfactual Replay

- [x] 1. Legacy switch allow-list
  - Done: fuzz/legacy_switches.py (5 switches); exact-once test per switch. (2026-11-22)
  - Create `fuzz/legacy_switches.py` with SWITCHES (MERGE_ON_HEADER, PIC9_8V99_WRAP, EDIT_7_DIGITS,
    STALE_FOOTER, NUMVAL_LENIENT), `build_shadow()` with the exactly-once rule
  - _Requirements: 1.1, 1.2, 1.3, 1.5_

- [x] 2. Isolated shadow worker
  - Done: fuzz/shadow_worker.py; timeout and id-refusal tests. (2026-11-22)
  - Create `fuzz/shadow_worker.py` (stdin/stdout JSON, `-I`, id validation, per-switch-set module cache)
  - Parent helper `run_variants()` with timeout; failures become error results
  - _Requirements: 1.3, 2.1, 2.2, 2.3_

- [x] 3. Proof logic
  - Done: fuzz/counterfactual.py; added PARTIAL_PROVEN, SHADOW_INVALID, PARTIAL_NOT_REPRODUCED and cobol_reads_past_eof during implementation (see design). (2026-11-22)
  - Create `fuzz/counterfactual.py`: SWITCH_FOR_RULE, `plan_variants`, `decide`, `replay_cases`
  - Leave-one-out minimal causal set, second batch when needed; NO_ORACLE prefix check; REFUSAL_ONLY
  - _Requirements: 3.1–3.6_

- [x] 4. Tests
  - Done: tests/test_counterfactual.py, 29 passed. (2026-11-22)
  - `tests/test_counterfactual.py`: switches apply once; ∅ shadow == port on golden inputs; unknown ids
    refused; pinned counterexamples PROVEN with expected switch (live COBOL); mutant hidden in a D5 case is
    NOT_REPRODUCED
  - _Requirements: 1.2, 1.4, 3.3, 3.4_

- [x] 5. Corpus audit
  - Done: counterfactual-valid/adversarial-s2026-n1000-r2.json (0 PORT_DEFECT, 0 UNRESOLVED, balanced); negative control n300-r3 (17/21). (2026-11-22)
  - `scripts/counterfactual_audit.py` (seeded regeneration, memory guard, batching, accounting, `-rN`)
  - Run valid and adversarial, 1,000 cases each; record evidence
  - _Requirements: 4.1–4.4_

- [x] 6. Surface results
  - Done: /api/evidence, report.json/html, README, TEST-REPORT §8, ARCHITECTURE. (2026-11-22)
  - `/api/evidence` and `scripts/build_report.py` include the latest counterfactual audits (content-ranked)
  - Docs: README, TEST-REPORT, ARCHITECTURE, discrepancy register note
  - _Requirements: 4.3_
