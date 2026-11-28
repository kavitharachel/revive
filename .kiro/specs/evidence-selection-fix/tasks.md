# Implementation Plan — Evidence selection and Windows console fixes

- [x] 1. Reproduce B1 on a clone-like copy (old `server.py` from `2fbb263`, equal mtimes) → shows 82.4 %
  - _Requirements: 1.5_
- [x] 2. Add `fuzz/evidence_select.py`; use it in `server.py` and `scripts/build_report.py`
  - _Requirements: 1.1–1.4_
- [x] 3. Add `tests/test_evidence_select.py` (7 tests) and register it in `scripts/verify_all.py`
  - _Requirements: 1.5_
- [x] 4. Add `fuzz/console.py`; call it from every entry point (9 scripts + new ones)
  - _Requirements: 2.1–2.3_
- [x] 5. Verify: old code → 82.4 %, new code → 100 % on the same copy; e2e runs without `PYTHONIOENCODING`
  - _Requirements: 1.5, 2.1_
