# Tasks: Universal Migration Truth Engine

> Provenance: see requirements.md. A task is ticked only after the named check passed.

- [x] 1. Phase 1 assessment and baseline (design.md). Baseline `cdd21fc`.
- [x] 2. Extract engine/ (switchset, replay, shadow_worker, discover, verdict, ledger, challenge,
      pairs); COBOL adapter `pairs/cobol_invoice.py`; fuzz/ delegates.
      Check: 283 tests; all 27 COBOL cards identical to the committed run
      (`evidence/challenge-results-20261128T130924Z.json` vs `…123215Z.json`). Commit 64595d2.
- [x] 3. Generic Node.js oracle with sandbox (`engine/node_runner.js`, `engine/node_oracle.py`).
      Check: `tests/test_engine.py::test_node_runner_is_sandboxed`.
- [x] 4. js-python pair: legacy, port, switches, ledger, mutants, goldens from Node, adapter.
      Check: goldens reproduce under Node; canonical passes them; switch fidelity 360/360 vs Node.
- [x] 5. JS blind challenge, seed 2026 and held-out seed 7 (all 16 cards).
      Done: `challenge-results-js-python-20261128T133102Z.json`, `…133916Z.json`: 14 correct, JM3 held, JM12 missed, 0 false alarms (both seeds).
- [ ] 6. Benchmark targeted vs random, held-out seeds, both pairs.
      js-python done (13/15 vs 6/15, `benchmark-discovery-js-python-20261128T134436Z.json`).
      cobol-python NOT done: the run was stopped by the tool for low system memory.
- [x] 7. Unified UI: pair selector, source/port view, sealed card per pair. Check: browser.
      Done: COBOL and JS decks, code view, JS cards played (PORT DEFECT; APPROVED DIVERGENCE with J1/J2 proofs).
      Fixed on the way: stale deck on slow first deal, false SIMULATION banner on cold start, code pane
      overflow, duplicated log events from overlapping polls, hard-coded golden count.
- [ ] 8. Full regression, e2e, fresh clone; docs; winner-readiness assessment.
      Full suite: 288 passed, 2 failed under memory pressure (both pass on re-run: 62/62 in their modules);
      e2e 26/26; docs written. Fresh clone of this branch: pending.
- [ ] 9. VBA pair - NOT STARTED (needs owner to enable VBA project access or provide an .xlsm).
