# Tasks: Blind Defect Challenge

> Provenance: see `requirements.md`. A task is ticked only after the named check passed.

- [x] 1. Declared-fixes ledger: `evidence/declared-fixes-ledger.json`, `fuzz/ledger.py` with
      validation (Req 1.1, 1.2). Test: `tests/test_challenge.py::test_ledger_*`.
- [x] 2. `FIX-<SWITCH>` ports in `fuzz/shadow_worker.py` (design "Ports behind cards").
      Test: `test_fix_port_*`.
- [x] 3. Boundary mining and rounding-tie solver in `fuzz/boundary.py` (Req 2.3, 2.4).
      Test: `test_boundary_*`, `test_tie_*`.
- [x] 4. Black-box discovery + minimisation in `fuzz/discover.py` (Req 2, 3).
      Test: `test_discover_is_blind`, `test_discover_finds_*`.
- [x] 5. Cards, sealing, verdict, reveal in `fuzz/challenge.py` (Req 4, 5).
      Test: `test_challenge_sealed_*`, `test_challenge_verdict_*`.
- [x] 6. Server endpoints with background run and 409 (Req 5.1, 6). Test: `test_server_challenge_*`.
- [x] 7. UI section "Blind Challenge" polling real events (Req 6.1). Check: browser run.
      Done 2026-11-28: three cards played in Chrome (PORT DEFECT x2 with reveal, APPROVED
      DIVERGENCE x1); two display bugs found and fixed (stage 1 stuck on "running"; meters not
      refreshed from final totals); verdict legend added; no console errors.
- [x] 8. `scripts/challenge_all.py`: all cards, saved results (Req 7). Check: evidence file.
      Done 2026-11-28: `evidence/challenge-results-20261128T123215Z.json` (seed 2026) and
      `…124923Z.json` (held-out seed 7); 283 tests pass.
- [x] 9. Full regression, e2e, hook, fresh-clone verification.
      Done 2026-11-28: 283 tests, hook 6/6 PASS, e2e 26/26, 12/12 bundles, fresh clone of
      c7aa5b3 (283 tests, hook, bundle, M8 card).
