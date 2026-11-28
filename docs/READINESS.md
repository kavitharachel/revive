# Submission readiness — updated 2026-11-22

| # | Gate | Result | Evidence |
|---|---|---|---|
| 1 | Baseline integrity | **PASS** | COBOL source/binary, test inputs, golden files and 4 baseline tests unchanged vs `2fbb263` (verify_all hash check; `hook_verify` 10/10) |
| 2 | Regression tests | **PASS** | 230 passed, 0 failed — `evidence/test-results-20261122T025612Z.json` |
| 3 | Differential tests | **PASS** | Rerun identical: valid 909/1000, adversarial 547/1000; all balanced, 0 unexplained, 0 genuine crashes |
| 4 | Causal proof (new) | **PASS** | Counterfactual audit 2 × 1,000: 0 PORT_DEFECT, 0 UNRESOLVED; negative control 17/21 mutants caught (M16, M18 equivalent; M19, M21 UNRESOLVED) |
| 5 | Forensic Case File (new) | **PASS** | 12 bundles, 12/12 re-verified by `scripts/verify_verdict.py`; API + UI panel; e2e 19/19 |
| 6 | B1 stale score on clone | **PASS** | Old code 82.4 %, new code 100.0 % on a clone-like copy; regression test |
| 7 | B2 Windows console | **PASS** | e2e 19/19 with cp1252 stdout; control print fails without the fix |
| 8 | GUI demonstration | **NOT VERIFIED** | Served page, APIs and JS syntax checked; no browser view, no screenshots |
| 9 | Kiro hook firing | **NOT VERIFIED** | Kiro IDE not installed; only manual runs of `scripts/hook_verify.py` |
| 10 | Hackathon compliance | **NOT VERIFIED** | Official rules page returned 403; Kiro Crew vs Kiro IDE question open |
| 11 | Submission | **BLOCKED** | Needs owner: commit + email decision, public repo, video, screenshots, Devpost form |

## Remaining manual actions (owner)

1. Read the official rules signed in. Confirm the deadline and whether Kiro Crew work counts.
2. Decide the commit author email (personal Gmail is in `2fbb263`), then approve committing the 2026-11-22 work.
3. Install the Kiro IDE, edit `python/invoice.py`, and record the hook firing.
4. Decide on the line naming other private projects in `.kiro/steering/project.md`.
5. Start `python server.py`, open http://127.0.0.1:7878/, record the video per `docs/DEMO-SCRIPT.md`.
6. Take the screenshots listed there.
7. Approve creating the public repo and pushing.
8. Decide the app URL approach (`docs/ARCHITECTURE.md`, Hosting).
9. Fill and submit the Devpost form using `docs/SUBMISSION.md`.
