# Devpost submission draft — REVIVE (final draft 2026-12-01 by Claude Code; owner edits and submits)

> Status markers: **NOW** = on `main`, verified · **[K…]** = only if that Kiro task passes review —
> otherwise delete the sentence · **CONCEPT** = design only, never described as working.

Every number below comes from a named evidence file. Fields in **[brackets]** must be filled from
real results only; delete a sentence rather than guess. Deadline: **4 Dec 2026, 2:00 pm PT**
(5 Dec 03:30 IST). Category: **Resurrection**.

## Copy-paste fields (verified 2026-12-01)

| Devpost field | Value |
|---|---|
| Project name | REVIVE — Migration Truth Engine |
| Elevator pitch / tagline | REVIVE runs the real legacy program beside its migrated port, finds the transactions where they disagree, and proves which differences are approved corrections and which are regressions. |
| Category | Resurrection |
| Built with | python, gnucobol, cobol, node.js, javascript, docker, github-actions, github-pages, kiro |
| Try it out — app | https://kavitharachel.github.io/revive/ (replay of recorded runs, labelled REPLAY MODE) |
| Try it out — code | https://github.com/kavitharachel/revive (MIT licence; `.kiro/` at the root) |
| Live backend | not deployed — add the Render URL only after `docs/DEPLOY-RENDER-FREE.md` §4 passes |
| Video demo link | **owner: YouTube URL after upload (public, < 3 min)** |
| Thumbnail | `docs/screenshots/public-site-1920-viewport.png` |
| Image gallery | `docs/screenshots/app-casefile-d5-canonical-approved.jpg`, `app-casefile-d5-M2-regression.jpg`, `rehearsal-1-cobol-card15-M8.jpg`, `rehearsal-3-js-card12-JM4.jpg`, `public-site-mobile-390.png` |
| Kiro write-up | section "How we used Kiro" below — only verified facts; extend after S1/S2 pass review |
| Team / eligibility | owner (resident of India; India is not on the excluded list) |

## Links

| Field | Value |
|---|---|
| Public repository (MIT) | https://github.com/kavitharachel/revive |
| Working app — replay (always on) | https://kavitharachel.github.io/revive/ — labelled REPLAY MODE: recorded runs, no execution |
| Working app — live | **[Render URL if deployed and verified per docs/DEPLOY-RENDER-FREE.md; otherwise: "run `python server.py` locally — instructions in README"]** |
| Video (< 3 min, public YouTube) | **[URL]** |

## Tagline (≤ 200 characters)

> REVIVE runs the real legacy program beside its migrated port, finds the transactions where they
> disagree, and proves which differences are approved corrections and which are regressions.

## About the project

**Inspiration.** Migration tools compare a port with the legacy program and call every difference a
bug. But teams often *fix* legacy defects during a migration on purpose. A checker that cannot tell an
approved correction from an accidental regression either blocks every release or gets switched off.

**What it does.** REVIVE treats the compiled legacy program — real GnuCOBOL, or real Node.js — as the
oracle. It searches for transactions where the port and the legacy program disagree, shrinks each to a
minimal counterexample, and then runs **counterfactual replay**: each legacy behaviour the port
deliberately does not copy is re-created, one at a time, inside an isolated copy of the port. A
difference is accepted as an approved correction only if that copy reproduces the legacy report
**byte for byte**. Otherwise it is a regression; if neither can be shown, the release is held for a
human.

**Measured, blind.** 43 sealed builds across two language pairs; the engine never sees the label
(`evidence/challenge-results-20261129T014856Z.json`, `evidence/challenge-results-js-python-20261128T133102Z.json`):

| Pair | Regressions caught | Approved releases recognised | False alarms | Held | Missed |
|---|---|---|---|---|---|
| COBOL → Python | 17 / 19 | 6 / 6 | 0 | 1 regression (M19) + 1 equivalent build (M16) | 1 (M21) |
| JavaScript → Python | 9 / 11 | 4 / 4 | 0 | 1 (JM3) | 1 (JM12) |

Equivalent builds (code changed, behaviour not) are not counted as regressions: M16 held, M18 and
JM10 judged APPROVED DIVERGENCE — none raised a false alarm.

Targeted search vs the same budget of random inputs: JS 13/15 vs 6/15, COBOL 8/18 vs 3/18
(`evidence/benchmark-discovery-*.json`). We publish our misses.

**Free-tier sizing (simulation).** The real Docker image run at 0.1 CPU / 512 MB on a GitHub runner
played all 43 cards with the same verdicts as recorded; **[max card time, peak MiB from
evidence/constrained-probe-*.json]**.

## How we built it

Python standard library engine (`engine/`) **NOW**, one adapter per language pair (`pairs/`), real
GnuCOBOL 3.2 and Node.js as oracles, a local web UI, case files with SHA-256 provenance, and a
static replay site generated from the evidence files. Linux verification runs on every push in a
Debian container (GitHub Actions): golden outputs, 12 case-file verdicts, COBOL and JS smoke cards.

## How we used Kiro — **owner must make this exact and truthful**

Facts that can be stated today (`docs/KIRO_USAGE.md`):
* Kiro's own agent (Kiro Crew, KAS backend) worked on REVIVE on 2026-11-09: 16 turns, 50.19 credits.
* `.kiro/steering/` (project identity, COBOL behaviour rules, verification protocol) and
  `.kiro/specs/` (requirements with EARS criteria, design, tasks) drive the work; a spec was written
  before each feature.
* Most later implementation was done with Claude Code and is **not** claimed as Kiro usage.

**[Add only after it has happened and been reviewed:]** K1 — Kiro's agent built the REVIVE MCP server
and answered "is this release safe?" by calling `run_card` / `get_case` (transcript
`docs/reviews/K1-transcript.md`). K2 — Kiro created a PreToolUse guard hook that blocked its own
attempt to edit the golden files, and a file-save hook that re-runs verification
(`evidence/hook-runs/*-kiro-hook.json`).

## Why two regressions were missed (we publish this)

* **JM12** accepted prices with three decimals. The input also triggered a rule the port must
  *refuse*, but the verdict only checked the rule that replay proved (float money), so the case was
  credited as approved. Fix in evaluation: a contract-conformance check on every detected
  refuse-rule — **[K6, pre-registered, adopted only with 0 false alarms on three seeds]**.
* **M21** re-introduced a legacy behaviour (D2). On those inputs it equals COBOL, which a
  legacy-compatible release may legitimately do; output alone cannot separate them. Planned:
  releases declare the corrections they claim **[not built]**.

## Not built yet (stated so nobody mistakes the design for the product)

Migration Court records, assurance report, repair loop, appeal, in-app Copilot sidebar and the
Command Center layout are **CONCEPT / planned Kiro tasks** (`docs/KIRO-ENHANCEMENT-PLAN-2026-12-01.md`).

## Challenges

Proving a legacy *defect* (not just a difference) needed byte-exact replay; Windows vs Linux builds of
the same COBOL; keeping sealed cards sealed through the UI; publishing misses instead of tuning them away.

## Accomplishments

Zero false alarms on 10 approved releases while catching 26 of 30 regressions blind; every verdict
re-checkable from a downloadable bundle; the same engine for COBOL and JavaScript.

## What we learned / what's next

Finite testing is not proof — REVIVE says so on every page. Next: Migration Court records, an
assurance report per release, and Kiro as an evidence-grounded copilot over MCP.

## Disclosures (keep)

* The COBOL program was written for this project and is compiled by real GnuCOBOL 3.2.0; it is not
  decades-old production code. Agreement is shown for seeded, bounded runs only.
* Counterfactual switches are emulations; they count only on a byte-exact match with the real binary.
* The replay site shows recorded runs; it never executes code.
