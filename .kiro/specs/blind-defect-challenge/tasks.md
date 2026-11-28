# Tasks: Blind Defect Challenge

> Provenance: see `requirements.md`. A task is ticked only after the named check passed.

- [ ] 1. Declared-fixes ledger: `evidence/declared-fixes-ledger.json`, `fuzz/ledger.py` with
      validation (Req 1.1, 1.2). Test: `tests/test_challenge.py::test_ledger_*`.
- [ ] 2. `FIX-<SWITCH>` ports in `fuzz/shadow_worker.py` (design "Ports behind cards").
      Test: `test_fix_port_*`.
- [ ] 3. Boundary mining and rounding-tie solver in `fuzz/boundary.py` (Req 2.3, 2.4).
      Test: `test_boundary_*`, `test_tie_*`.
- [ ] 4. Black-box discovery + minimisation in `fuzz/discover.py` (Req 2, 3).
      Test: `test_discover_is_blind`, `test_discover_finds_*`.
- [ ] 5. Cards, sealing, verdict, reveal in `fuzz/challenge.py` (Req 4, 5).
      Test: `test_challenge_sealed_*`, `test_challenge_verdict_*`.
- [ ] 6. Server endpoints with background run and 409 (Req 5.1, 6). Test: `test_server_challenge_*`.
- [ ] 7. UI section "Blind Challenge" polling real events (Req 6.1). Check: browser run.
- [ ] 8. `scripts/challenge_all.py`: all cards, saved results (Req 7). Check: evidence file.
- [ ] 9. Full regression, e2e, hook, fresh-clone verification.
