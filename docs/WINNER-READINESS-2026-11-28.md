# Winner-readiness assessment — 2026-11-28 (evidence-backed, not a score)

Branch `feature/universal-engine` (local, not pushed). Every claim below names its evidence file.
Competitor facts come from the 2026-11-22 repository inspection (`WINNER-READINESS.md` §3) and were
not re-checked or reproduced.

## What REVIVE can now demonstrate

| Claim | Evidence |
|---|---|
| The legacy program is really executed (GnuCOBOL binary; Node.js) | `fuzz/oracle.py`, `engine/node_oracle.py`, goldens with runtime + hashes |
| One forensic engine, two language pairs, no duplicated logic | `engine/`; `tests/test_engine.py`; COBOL parity 27/27 identical (`challenge-results-20261128T130924Z.json` vs `…123215Z.json`) |
| Separates approved legacy corrections from regressions, blind | COBOL: 17/19 caught, 6/6 approved, 0 false alarms (seed 2026; seed 7: 0 missed). JS: 9/11 caught, 4/4 approved, 0 false alarms (seeds 2026 and 7) |
| Finds defects golden tests miss | COBOL M7, M8, M12, M20; JS JM1, JM7, JM8 caught although all goldens pass |
| Targeted search beats random at equal budget | JS: 13/15 vs 6/15 (`benchmark-discovery-js-python-20261128T134436Z.json`). COBOL benchmark **not completed** (stopped for low memory) |
| Generalises to unseen mutations | the 12 JS mutants were written before any JS run; no engine change after seeing them; the two non-catches fall in the two limitation classes already documented for COBOL |
| Honest accounting | every miss, hold, false alarm and rejected experiment is in `docs/BLIND-CHALLENGE.md` and the specs |

## Against COBOL Coroner (as inspected 2026-11-22)

| | Coroner | REVIVE |
|---|---|---|
| Real legacy oracle | yes (GnuCOBOL) | yes (GnuCOBOL, Node.js) |
| Languages | COBOL → Java | COBOL → Python, JavaScript → Python, shared engine |
| Oracle may be wrong, with proof (declared corrections + counterfactual replay) | no (COBOL is truth) | yes |
| Blind regression-vs-correction challenge | no | yes, two pairs |
| Real-world legacy code | AWS CardDemo path | no (programs written for this project) |
| Live hosted demo | yes | no (Linux image prepared, not built) |
| Kiro evidence | very strong | weak: specs in Kiro format written by Claude Code; Kiro IDE/CLI not installed; hook never observed |
| Mainframe data traps (EBCDIC, COMP-3) | yes | no |

## Biggest remaining risks (ranked)

1. **Kiro usage** — the hackathon is about Kiro; REVIVE's Kiro story is the weakest of the serious
   entries. Only the owner can fix this (install Kiro, do real work in it, record it).
2. **No live URL** — judges must run it locally. Deployment needs owner approval and an account.
3. **Rules not verified** — the 2026 rules/rubric page could not be read (HTTP 403 earlier; search
   found only 2025 criteria and a third-party listing: submissions close 4 Dec 2026). Owner must read it.
4. **Synthetic legacy code** — both legacy programs were written in 2026 for this project.
5. **Known blind spots** — M21/JM12 class and SHADOW_INVALID holds (M16, M19, JM3).

## Owner actions that would most improve the entry

1. Install Kiro (`winget install Amazon.Kiro` or the Kiro CLI), sign in, and do real, recorded work
   in it (e.g. the VBA pair spec), then let the hook fire.
2. Approve (or reject) hosting on one Fly.io machine (`docs/DEPLOYMENT-LIVE.md`).
3. Read the official rules signed in; confirm category and deadline.
4. Record the demo from a live run (`docs/DEMO-SCRIPT.md`).
