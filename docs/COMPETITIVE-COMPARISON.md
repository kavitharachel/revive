# REVIVE vs COBOL Coroner (and the other inspected entries)

Basis: the repositories were inspected on 2026-11-22 (`WINNER-READINESS.md`, section 3). They were
**not re-inspected or run** for this update; their numbers are their own claims and remain
unverified. REVIVE's numbers below come from evidence files in this repository.

## Where Coroner is ahead (say so)

| | COBOL Coroner | REVIVE |
|---|---|---|
| Real-world COBOL | audits a path in AWS CardDemo | invoice program written for this project in 2026 (real GnuCOBOL 3.2, not legacy code) |
| Live hosted demo | yes | not deployed; Linux image prepared, not built (`docs/DEPLOYMENT-LIVE.md`) |
| Kiro evidence | many specs, skills, custom agent, MCP, review log | Kiro-format specs written by Claude Code; Kiro IDE/CLI not installed; hook never seen firing |
| Mainframe data traps | EBCDIC collation, COMP-3, zoned overpunch, REDEFINES | none (invoice.cob has no COMP-3 or signed fields) |

## What both do

A real GnuCOBOL binary as the oracle, field-level differences, money shown from the two reports,
a verdict and SHA-256 provenance.

## What REVIVE does that Coroner does not (as inspected)

1. **The oracle is allowed to be wrong, with proof.** Coroner treats the COBOL as the truth.
   REVIVE keeps a machine-checked ledger of declared corrections (`evidence/declared-fixes-ledger.json`,
   D1–D9) and accepts a difference only if re-creating that one COBOL behaviour inside an isolated
   copy of the port reproduces the COBOL report **byte for byte** (counterfactual replay).
2. **It separates approved legacy corrections from unintended regressions blind.** In the Blind
   Defect Challenge the engine is given only a function that runs a hidden port. Behind 27 sealed
   cards are 21 seeded changes and 6 releases whose only differences are declared corrections. The
   engine must find a failing transaction, minimise it and decide which kind it is.
3. **Hidden-defect discovery beyond golden tests.** Boundaries are mined from the COBOL source
   (PIC sizes, edit masks, IF literals), rounding ties are solved exactly, and malformed fields are
   swept one at a time.
4. **It reports its own failures.** Every measured miss and false alarm is kept, with the change it
   led to (`.kiro/specs/blind-defect-challenge/requirements.md`).

## Measured Blind Challenge result (seed 2026, 27 cards, `evidence/challenge-results-20261128T123215Z.json`)

| | Count | Cards |
|---|---|---|
| Unintended regressions caught (PORT_DEFECT) | 17 of 19 | M1–M15, M17, M20 |
| Regressions missed | 1 | M21 (see limits) |
| Held for human review (UNRESOLVED) | 2 | M19 (regression), M16 (equivalent change) |
| Equivalent change judged like the shipped release | 1 of 2 | M18 |
| Approved releases recognised (APPROVED_DIVERGENCE) | 6 of 6 | canonical + 5 single-correction releases |
| False alarms | 0 | |
| Regressions that pass all 4 golden tests | 6 | M7, M8, M12, M19, M20, M21 — REVIVE caught 4 of them |

HELD (UNRESOLVED) is not counted as caught.

## Honest limits of the comparison

* M21 undoes one declared correction (D2), so it behaves like a legacy-compatible release that
  keeps D2. On the inputs found it is indistinguishable from approved releases; telling them
  apart would need a statement of which corrections a release claims. A rule that caught it
  produced four false alarms and was rejected.
* The engine was refined three times against measured runs on seed 2026. On held-out seed 7
  (`evidence/challenge-results-20261128T124923Z.json`): 17 of 19 caught, 0 missed, 3 held
  (M16, M19, M21), 6 of 6 approved releases recognised, 0 false alarms.
* Coroner's numbers and features were read from its repository, not reproduced.
