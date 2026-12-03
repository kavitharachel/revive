# Devpost submission draft — REVIVE (first draft 2026-12-01 by Claude Code; Kiro and results sections updated 2026-12-03 by Kiro's IDE agent; owner edits and submits)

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

**Measured, blind.** 43 sealed builds across two language pairs; the engine never sees the label. Both decks were re-run in
full on the final code on 2026-12-03 (`evidence/challenge-results-20261203T051354Z.json`: 27/27 cards, GnuCOBOL 3.2.0,
266.5 s; `evidence/challenge-results-js-python-20261203T050842Z.json`: 16/16 cards, Node.js v24.18.0; seed 2026). They gave the
same counts as the first runs (`evidence/challenge-results-20261129T014856Z.json`, `…-js-python-20261128T133102Z.json`):

| Pair | Regressions caught | Approved releases recognised | False alarms | Held | Missed |
|---|---|---|---|---|---|
| COBOL → Python | 17 / 19 | 6 / 6 | 0 | 1 regression (M19) + 1 equivalent build (M16) | 1 (M21) |
| JavaScript → Python | 9 / 11 | 4 / 4 | 0 | 1 (JM3 in the first run; **owner: confirm the held card in the 2026-12-03 file**) | 1 (JM12) |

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

## How we used Kiro (updated 2026-12-03 from `docs/KIRO_USAGE.md`; every line has a record)

* **Kiro IDE agent, native MCP.** In session `sess_756ad0bb-…` Kiro's agent called the project's own MCP server
  (`.kiro/settings/mcp.json`): `list_cards`, `run_card` for card 15, `get_evidence` and `get_case`. `run_card` ran the real
  GnuCOBOL binary. Result: PORT_DEFECT although golden tests pass 4 of 4. The case was shrunk 6 → 2 records with 19 oracle
  runs, and the grand total is 999999.99 in COBOL against 0.00 in the port (run id
  `challenge-results-mcp-20261202T143623Z-card-15-s2026-cobol-python`).
* **Kiro IDE hooks, observed firing.**
  * `fileEdited` → `askAgent` re-runs the forensic check whenever `server.py` or the port changes. Records are in
    `evidence/hook-runs/*-kiro-hook.json`, and the IDE log lines are quoted in `docs/KIRO_USAGE.md`.
  * The `PreToolUse` guard received real payloads and blocked the agent's own `fs_write` outside the repository with exit 2;
    the tool did not run (`docs/reviews/K2-native-hook-evidence.md`).
  * Not yet observed: a native block of a write to a protected file inside the repository.
* **Kiro IDE agent, code.** The premium UI layer and the repair release gate (sessions `sess_756ad0bb-…`). In session
  `sess_f7cb6dec-…`: the hold-out fence refactor, the seven-view browser verification and a start-up navigation fix, and a
  full re-run of the JavaScript deck on the current code.
* **Steering and specs.** `.kiro/steering/` (COBOL rules verified against the binary, verification protocol, evidence-only
  Copilot rules) and `.kiro/specs/` (EARS requirements, design, tasks, written before the code).
* **Other AI assistance, not claimed as Kiro use.** Most of the engine, the JavaScript pair, the blind challenge, the replay
  site and several specs were written by **Claude Code**. Some work was done in Kiro Crew chats where the engine that wrote
  each message is not recorded. `docs/KIRO_USAGE.md` lists which tool did what.

## Why two regressions were missed (we publish this)

* **JM12** accepted prices with three decimals. The input also triggered a rule the port must
  *refuse*, but the verdict only checked the rule that replay proved (float money), so the case was
  credited as approved. Fix in evaluation: a contract-conformance check on every detected
  refuse-rule — **[K6, pre-registered, adopted only with 0 false alarms on three seeds]**.
* **M21** re-introduced a legacy behaviour (D2). On those inputs it equals COBOL, which a
  legacy-compatible release may legitimately do; output alone cannot separate them. Planned:
  releases declare the corrections they claim **[not built]**.

## Built since the first draft (local app; verified 2026-12-03)

* **Migration Court**: each candidate shows three stages. Stage 1 is the regression allegation, stage 2 checks whether a
  declared correction reproduces the legacy output byte for byte, and stage 3 is the verdict.
* **Repair safety**: repair proposals are rebuilt and reverified on a new seed. A proposal that differs from the shipped code
  is compared on long orders and marked UNSAFE if it behaves differently; one JavaScript repair that passed reverification
  was caught this way. Nothing is ever released automatically, and a person decides.
* **K6 hold-out experiment**: 15 new mutants frozen before the run, 45 runs, 28 caught with or without the candidate rule,
  gain 0, 0 control false alarms. The rule stays disabled (`evidence/k6-holdout-summary-20261202T123252Z.json`).
* **Evidence assistant**: answers five fixed questions with no AI model, from the selected evidence, citing the run id.
* **Assurance report**: one printable report per evidence run.
* **Verification**: 594 regression tests pass (15 skipped, each explained in `docs/FINAL-READINESS-2026-12-03.md`); 26 of 26
  end-to-end checks; 53 of 53 real-browser checks.
* **Replay site** (always on, REPLAY only):
  * card 15, the Migration Court's three stages, the evidence assistant with recorded answers, Repair Studio, the K6 hold-out
    and Kiro evidence, beside the blind challenge for both pairs;
  * every value comes from an evidence file;
  * redacted copies (user paths removed) are marked in the manifest.

  **[Owner: keep this item only after `scripts/build_site.py` and `tests/test_site.py` pass and the page was checked at 1440
  and 360 px.]**
* Not built: an appeal workflow and a hosted live backend.

## Story for judges (each claim has a file)

1. **Real legacy execution.** The oracle is the compiled GnuCOBOL binary (or Node.js), not an expected value someone typed.
2. **Hidden financial regression.** Card 15 passes all four golden tests, yet one invoice disappears: grand total 999999.99
   becomes 0.00 on a 2-record input found and minimised against the real binary.
3. **Corrections versus defects.** Migrations fix legacy bugs on purpose. REVIVE accepts a difference only when re-creating
   the declared legacy behaviour inside the port (counterfactual replay) reproduces the legacy report byte for byte.
4. **Measured blind.** 43 sealed builds: 26 of 30 regressions caught, 10 of 10 approved releases recognised, 0 false alarms.
   The misses are published.
5. **Unsafe repair detection.** Passing reverification is not proof. One JavaScript proposal passed it, but computed TOP LINE
   from the first 10 lines only (`evidence/repair-audit-20261202T124207Z.json`). It is shown as UNSAFE and is never releasable.
6. **Humans decide.** REVIVE never approves a release. It shows the proof and a person decides.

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
