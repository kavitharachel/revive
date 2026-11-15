# Task List: REVIVE Phase 1

## Status Key
- [x] Done
- [-] In progress
- [ ] Not started

---

## Phase 1: COBOL Reference + Golden Outputs

- [x] T01 Create project folder structure
- [x] T02 Write .kiro/steering/project.md
- [x] T03 Write .kiro/steering/cobol-rules.md
- [x] T04 Write .kiro/steering/verification.md
- [x] T05 Write .kiro/specs/requirements.md
- [x] T06 Write .kiro/specs/design.md
- [x] T07 Write .kiro/specs/tasks.md (this file)
- [x] T08 Write cobol/invoice.cob
- [x] T09 Compile invoice.cob with cobc
- [x] T10 Create cobol/testdata/input_basic.dat
- [x] T11 Create cobol/testdata/input_edge.dat
- [x] T12 Create cobol/testdata/input_invalid.dat
- [x] T13 Run COBOL on basic input, capture golden/output_basic.txt
- [x] T14 Run COBOL on edge input, capture golden/output_edge.txt
- [x] T15 Run COBOL on invalid input, capture golden/output_invalid.txt
- [x] T16 Write python/invoice.py skeleton (stub, not yet functional)
- [x] T17 Write tests/test_differential.py
- [x] T18 Write tests/test_property.py
- [x] T19 Write tests/test_mutation.py
- [x] T20 Write scripts/compile.ps1
- [x] T21 Write scripts/run_golden.ps1
- [x] T22 Write scripts/verify.ps1
- [x] T23 Write README.md with Kiro features documentation
- [x] T24 Verify all golden files captured, all scripts runnable

## Phase 2: Python Port ✅ COMPLETE

- [x] T25 Port COBOL to Python using Decimal arithmetic
- [x] T26 Discover actual GnuCOBOL rounding mode (HALF_UP not HALF_EVEN)
- [x] T27 Add rounding-probe golden scenario (input_rounding.dat / output_rounding.txt)
- [x] T28 Activate and pass all Layer 1 differential tests (12/12)
- [x] T29 Activate and pass all Layer 2 invariant tests (4/4)
- [x] T30 Activate and pass all Layer 3 mutation tests (11/11)
- [ ] T31 Layer 2 random property test (1000 inputs) -- Phase 3

## Phase 3: Verification + Hooks ✅ COMPLETE

- [x] T32 Wire .kiro/hooks/auto-verify.json (PostToolUse on Python file changes)
- [x] T33 Implement 1000-input random property test (seed=42, batches of 20)
- [x] T34 Run full suite: 27/27 pass, 0 fail, 0 skip

## Phase 4.1: Real Execution Backend ✅ COMPLETE

- [x] T38 Build server.py — stdlib HTTP server, POST /api/compare
- [x] T39 Real COBOL execution via subprocess (no shell=True, timeout, tmpdir cleanup)
- [x] T40 Real Python execution via importlib (fresh module load per request)
- [x] T41 Server-side diff with structured mismatch reporting
- [x] T42 Input validation: size cap, field bounds, item limits
- [x] T43 UI updated: probes backend, uses real results, graceful JS fallback
- [x] T44 25 new server integration tests — all passing
- [x] T45 Full suite: 52/52 passing

## Phase 5: Demo + Submission (not started)
- [ ] T46 Write Kiroween submission document

## Phase A: Python corrections (2026-11-15) ✅
- [x] T47 Backup invoice.py + SHA-256 (backups/)
- [x] T48 Decision record docs/CHANGES-phaseA.md (D1-D9 classified)
- [x] T49 Fix D1 (non-item slot), D9 (TRIM); refuse D7/D8 input; D2 resync
- [x] T50 tests/test_phaseA_corrections.py (live COBOL oracle where COBOL is reference)
- [x] T51 Mutation engine M20-M21, footer oracle + contract kill sources

## Phase 3: Séance Trace 2.0 ✅
- [x] T52 fuzz/explain.py rule explainer with invoice.cob line citations
- [x] T53 server.py: /api/trace, /api/demo, /api/evidence, /api/counterexample(s); local-origin only
- [x] T54 ui/seance.html: LIVE / REPLAY / SIMULATION labels; false parity text removed
- [x] T55 fuzz/demo.py signature demonstration (M8 passes golden, caught by oracle)
- [x] T56 tests/test_trace_api.py

## Phase 4/5: Kiro + release
- [x] T57 .kiro/hooks/revive-verify.kiro.hook (when/then format) — execution NOT verified (Kiro IDE absent)
- [x] T58 scripts/verify_all.py, scripts/build_report.py -> evidence/report.json + report.html
- [x] T59 README, docs/ARCHITECTURE.md, docs/TEST-REPORT.md, docs/DEMO-SCRIPT.md, docs/SUBMISSION.md
- [ ] T46 Submit on Devpost (manual, needs owner approval)
