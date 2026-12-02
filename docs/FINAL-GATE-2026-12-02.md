# Final quality and submission-readiness gate, 2026-12-02

Decision: **GO for the software. FIX list for submission: owner actions only (section 3). No open product defect.**
Every number below comes from a run on this machine (Windows, Python 3.11.9, GnuCOBOL 3.2, Node, Microsoft Edge). Nothing was pushed or deployed.

## 1. Gate results

| # | Requirement | Status | Evidence |
|---|---|---|---|
| 1 | Hold-out catalogue, at least 10 new mutants, decks and counts unchanged | PASS | `mutations/holdout.py`: 7 COBOL + 8 JavaScript mutants; `tests/test_k6_holdout.py` checks patches apply once, are new, and decks stay 27 and 16 cards |
| 2 | Protocol and catalogue frozen and committed before the run; earlier timing limits documented | PASS | Commit `5252911` (protocol with SHA-256, catalogue, script, tests) precedes `bbc8e4c` (results). `docs/reviews/K6-protocol.md` addendum states that the first K6 protocol was committed after the seed 2026 and 7 runs |
| 3 | S5 acceptance test fixed by implementation | PASS | `tests/acceptance/test_s5_regression_detection.py` unchanged; it passes because 15 hold-out mutants, 3 seeds, both pairs and the summary exist. `refusal-obligation-summary-20261202T123324Z.json` |
| 4 | Refusal rule stays off unless evidence supports it | PASS (rule off) | Hold-out: 45 runs, caught 28 of 45 with and without the rule, **gained 0**, controls 0 false alarms. Earlier K6: 4 false alarms. `decision: KEEP_DISABLED`. `engine/court.py` flag is `False` |
| 5 | Old server restarted with the latest Command Center | PASS | Old process on 7878 (started 14:31) stopped; `scripts/demo_session.py` now serves 7878 from this tree |
| 6 | Real browser usability | PASS 33/33 | `evidence/browser-check-20261202T132312Z.json`: desktop, 360 px, keyboard, court, money, evidence, Copilot, assurance, repair, deep links, loading, error, live card, no JavaScript exception |
| 7 | Repair proposals evidence-backed; identical vs novel | PASS, with a finding | `evidence/repair-audit-20261202T124207Z.json`: 12 of 12 rebuilt from sealed port + one edit; 12 of 12 reverified on new seed 13; 9 identical to shipped code, 2 text-only variants, **1 behaves differently** (JavaScript card 7: TOP LINE limited to the first 10 lines) and still passed the reverifier |
| 8 | Guard hook on a disposable fixture | PASS for the script; NOT VERIFIED in the IDE | `tests/test_guard_fixture.py`: 9 write shapes blocked with exit 2 and the reason on stderr, ordinary calls allowed, real protected files hashed before and after. The hook has not been seen blocking a write inside the Kiro IDE |
| 9 | Native Kiro MCP invocation | NOT VERIFIED | This session's tool list has no `revive` tools. The server passes 29 protocol tests and a real stdio run, and `REVIVE_ACCEPT_HEAVY=1` acceptance plays card 15 (14 passed). It was driven by scripts, not by a Kiro MCP client |
| 10 | Full regression and acceptance | PASS | see section 2 |
| 11 | Documentation and a three-minute demonstration | PASS | `docs/DEMO-3MIN-FINAL.md`, README, `docs/KIRO_USAGE.md`, `docs/BLIND-CHALLENGE.md` |
| 12 | Screenshots committed | PASS | `docs/screenshots/final-desktop-*.png`, `final-mobile-*.png` (taken in the real browser by the check) |

## 2. Test results (exact)

| Run | Result |
|---|---|
| `python -m pytest -q tests --ignore=tests/test_differential.py` | **557 passed, 14 skipped, 0 failed** (138.9 s, run after the last code change) |
| `python scripts\verify_all.py` (scratch copy, the original 11 files incl. `test_differential.py`) | 230 passed, 0 failed, protected files unchanged (`evidence/test-results-20261202T131930Z.json`) |
| `python scripts\e2e_check.py` | 26 of 26 (`evidence/e2e-20261202T132015Z.json`) |
| `REVIVE_ACCEPT_HEAVY=1 pytest tests/acceptance/test_s2_copilot_mcp.py` | 14 passed (plays real card 15: PORT_DEFECT, 999999.99 in the case) |
| `python scripts\browser_check.py --live` | 33 of 33 |
| `git diff pre-kiro-agent-switch -- <protected files>` | empty |

**Skipped tests (14) and why**
* 1: `test_s2_copilot_mcp.py:132` plays a real card; skipped unless `REVIVE_ACCEPT_HEAVY=1`. Run separately, it passes (above).
* 13: `test_s3_court_and_guard.py` guard tests need `docs/reviews/K2-payload-sample.json`, a payload captured from a real Kiro hook. None was captured on this machine, and a copied sample from a public page would not be a capture. Not weakened or deleted. The behaviour is covered by `tests/test_guard.py` and `tests/test_guard_fixture.py`.

**Failed tests:** none in the final run. Failures seen during the work and fixed: a seed list in my own K6 test; the S5 hold-out test (now satisfied by implementation, test unchanged); and the first real-browser run, which failed 7 checks. Causes: harness mistakes (an Enter key event sent without its character, and two waits that matched the word "Loading"), plus two product defects the browser found: the 360 px layout overflowed (grid and two older sections, and small-screen CSS placed before the base rules that overrode it), and changing only the hash of an open page did not update the view (a `hashchange` handler was added).

## 3. Remaining items (all owner actions)

1. Read the official Kiroween rules signed in (the page returned 403 to automated reads; deadline and criteria are unconfirmed).
2. Prove the Kiro parts in the Kiro IDE, then record only what is seen:
   * MCP: Customize, Connections, MCP Servers, add a local server with command `python`, args `-E -s -m revive_mcp.server`, working folder = the `revive` folder. Ask the card 15 question and save the transcript over `docs/reviews/K1-transcript.md` (currently made by `scripts/mcp_probe.py`).
   * Hook: in the IDE, make the agent try to write `golden/output_basic.txt` in a throw-away clone; expected: blocked. If nothing happens, try the legacy `.kiro/hooks/revive-guard.kiro.hook` instead of `revive-guard.json`. Save the payload as `docs/reviews/K2-payload-sample.json` to un-skip 13 tests.
3. Record the video (`docs/DEMO-3MIN-FINAL.md`), fill in the Devpost form, push (needs your approval).
4. Decide whether to keep the evidence file that contains your Windows username in a temp path (`evidence/test-results-20261122T025405Z.json`) and `.kiro/steering/project.md` naming other projects. Not changed here.

## 4. Known limits
* The reverifier is not a proof of correctness: one wrong repair passed it twice.
* Fifteen hold-out mutants of two small synthetic programs, 3 seeds. Nothing is claimed for other programs.
* Browser checks cover Microsoft Edge only; 360 px is emulated; no screen-reader test.
* `scripts/demo_session.py` fixes the deck order for recording; plain `python server.py` deals a random order.
