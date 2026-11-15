# Submission readiness — 2026-11-15

| # | Gate | Result | Evidence |
|---|---|---|---|
| 1 | Baseline integrity | **PASS** | 16/16 protected files (COBOL source/binary, inputs, golden files, 4 baseline tests) match the 2026-11-13 manifest |
| 2 | Regression tests | **PASS** | 164 passed, 0 failed — `evidence/test-results-20261115T065707Z.json` |
| 3 | Differential tests | **PASS** | Golden 4/4 MATCH; valid 909/1000 (91 = D5, 0 money differences); all 2,000 cases accounted, 0 unexplained, 0 genuine Python crashes |
| 4 | Mutation + fuzzing evidence | **PASS** | 19/19 (100 %), oracle-only 17/19 (89.5 %); 2,000 seeded comparisons; PY_REJECT separated from PY_CRASH |
| 5 | Phase 3 functionality | **PASS** | `/api/trace`, `/api/demo`, REPLAY endpoints; 33 tests; e2e 14/14 (`evidence/e2e-20261115T065729Z.json`) |
| 6 | GUI demonstration | **NOT VERIFIED** | Served page, APIs and JS syntax checked; no human/browser visual check, no screenshots |
| 7 | Documentation | **PASS** | README, ARCHITECTURE, CHANGES-phaseA, D2-DECISION, TEST-REPORT, DEMO-SCRIPT, SUBMISSION, report.html |
| 8 | Repository safety | **PASS** (local) | Secrets / personal-data scan clean; no file > 100 KB; API local-origin only; local git repo, nothing pushed |
| 9 | Hackathon compliance | **NOT VERIFIED** | Official rules page returns 403; no public repo; hook execution not observed |
| 10 | Submission readiness | **BLOCKED** | Needs owner: public repo, video, screenshots, Devpost form, rules check |

## Remaining manual actions (owner)

1. Open the official rules signed in; confirm deadline (reported 4 Dec 2026, 2 pm PT) and requirements.
2. Review `docs/D2-DECISION.md` (Python resyncs; COBOL merges invoices).
3. Approve creating the public GitHub repo and pushing the local commit (keep `.kiro/`).
4. Set the licence holder name in `LICENSE` if desired.
5. Start `python server.py`, open http://127.0.0.1:7878/, record the video per `docs/DEMO-SCRIPT.md`.
6. Take the 5 screenshots listed there.
7. Upload the video publicly (< 3 min).
8. Decide the app URL approach (`docs/ARCHITECTURE.md`, Hosting).
9. If the Kiro IDE is available, edit `python/invoice.py` once and confirm the hook fires; record it.
10. Fill and submit the Devpost form using `docs/SUBMISSION.md`.
