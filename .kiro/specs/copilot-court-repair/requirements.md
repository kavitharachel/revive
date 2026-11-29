# Requirements — Migration Copilot, Migration Court, Autonomous Repair & Independent Reverification

> **Provenance.** Drafted 2026-11-29 by **Claude Code** (not Kiro) as the specification for Kiro's
> native agent (Kiro Crew, KAS backend) to implement. Kiro may refine these requirements in spec
> mode; every refinement must be dated and marked "refined by Kiro". Claude Code reviews and
> independently verifies each task (see `design.md` §8). No requirement here has been implemented.

## Context (measured facts this spec builds on)

* Shared forensic engine (`engine/`), two registered pairs: `cobol-python` (27 sealed cards: 19
  regressions, 2 equivalent changes, 6 approved releases) and `js-python` (16: 11, 1, 4).
* Seed 2026: COBOL 17/19 caught, M21 missed, M19 + M16 held; JS 9/11, JM12 missed, JM3 held;
  0 false alarms on both. Benchmarks: JS 13/15 vs 6/15 random; COBOL 8/18 vs 3/18.
* Known blind spots: (a) regression whose effect equals a declared correction (M21, JM12);
  (b) mutation on a line a legacy switch patches → replay impossible (M19, JM3).
* Hard constraints carried over: protected files `cobol/invoice.cob`, `cobol/invoice.exe`,
  `python/invoice.py`, `fuzz/legacy_switches.py`, everything under `golden/` and
  `evidence/casefiles/`, and every existing dated evidence file never change (new evidence is
  added as new files only); no AI-written expected values; only
  registered pairs are claimed; hosted mode accepts no user code.

## Glossary

* **Case** — one input on which the port and the real legacy program differ, with its minimal
  counterexample and counterfactual replay result (existing case file, schema `revive.casefile/2`).
* **Ruling** — the Court's decision on a case: `REGRESSION`, `APPROVED_CORRECTION`, `UNRESOLVED`.
  It maps 1:1 to the existing verdicts PORT_DEFECT / APPROVED_DIVERGENCE / UNRESOLVED.
* **Release ruling** — the Court's decision on a whole build: `BLOCK`, `APPROVE`, `HOLD`, `CLEAR`.
* **Repair candidate** — a source edit to a COPY of the port proposed by the Repairer.
* **Reverifier** — a separate process that decides whether a repair candidate is accepted,
  without access to the Repairer's internals or to any sealed-card information.

---

## R1 Migration Copilot (MIGRATE side, deterministic, no model calls at runtime)

**User story.** As a migration engineer, I want a dossier of the legacy program's risky behaviours
and the evidence covering each, so that I know what my port must reproduce, what it may correct,
and where nothing has been tested yet.

1.1 WHEN the user selects a registered pair THE SYSTEM SHALL produce a migration dossier listing
    every mined legacy behaviour (numeric thresholds and comparison literals from
    `engine/mining.py`, field formats/PIC clauses for COBOL, rounding points, record-structure
    rules) with the legacy source file and line it came from.
1.2 THE SYSTEM SHALL show, for every ledger rule, its decision (PRESERVE_LEGACY, DO_NOT_COPY,
    REFUSE_INPUT, NO_ORACLE) and the evidence that exercised it (count of cases, one minimal
    example, the evidence file), and SHALL flag rules with **zero** exercising cases as
    "untested".
1.3 WHEN discovery finds a discrepancy that no declared rule covers THE SYSTEM SHALL draft a
    ledger **proposal** (observed legacy behaviour, port behaviour, minimal counterexample, both
    outputs with SHA-256) in state `PROPOSED`.
1.4 THE SYSTEM SHALL NOT apply a proposal to `ledger.json` / `declared-fixes-ledger.json`
    automatically; acceptance requires an explicit local human action recorded with time and
    approver label; hosted mode SHALL NOT expose proposal acceptance at all.
1.5 THE SYSTEM SHALL generate a migration checklist whose every item links to a dossier entry or
    an evidence file; no item may be free text without evidence.
1.6 THE Copilot SHALL NOT read the mutant catalogue, card tables, sealed-card state or any port
    other than the one under study (enforced by an AST import test like
    `test_engine_discovery_uses_only_generic_pair_services`).
1.7 THE Copilot SHALL make no network or model (LLM) calls at runtime.

## R2 Migration Court (adjudication with explicit burden of proof)

**User story.** As a release manager, I want every difference tried like a case — evidence for and
against, a ruling with its standard of proof, and an appeal — so that I can defend the release
decision to an auditor.

2.1 WHEN a card run or case-file request produces cases THE SYSTEM SHALL open one docket entry per
    case with: docket id, input SHA-256, minimal counterexample, both real outputs, money deltas
    read from the outputs, and the declared rules the input triggers.
2.2 THE **prosecution** record SHALL contain the facts supporting `REGRESSION`: the difference, the
    absence of any covering rule, and every replay attempt that failed to reproduce the legacy
    output.
2.3 THE **defence** record SHALL contain each counterfactual replay attempt (switch set, shadow
    port hash, byte-exact match yes/no). A defence is **admissible only if** replay reproduces
    the real legacy output byte for byte (existing rule; unchanged).
2.4 THE **bench** SHALL rule using the existing verdict logic (`engine/verdict.py`) unchanged for
    every case where R2.6 does not apply; rulings SHALL be identical to the current verdicts on all
    recorded evidence (regression test over `evidence/challenge-results-20261129T014856Z.json`
    and `…js-python-20261128T133102Z.json` cards).
2.5 THE **release ruling** SHALL be: BLOCK if any case is REGRESSION; else HOLD if any is
    UNRESOLVED; else APPROVE if any is APPROVED_CORRECTION; else CLEAR ("no difference found —
    not proof of correctness").
2.6 **Refusal-obligation experiment (closes the M21/JM12 class if it survives).** WHEN the minimal
    counterexample triggers a REFUSE_INPUT rule AND the port produced output instead of refusing
    THE SYSTEM SHALL record prosecution evidence "refusal obligation breached". This rule SHALL be
    enabled only if, on seeds 2026 and 7 for both pairs, it produces **0 false alarms** on every
    approved and equivalent card; otherwise it stays disabled and the rejection with its numbers
    is recorded (the 2026-11-28 COBOL attempt "rule 1.5" failed this test; the new attempt must
    show why it differs, e.g. using only refusals the legacy program itself performs).
2.7 **Appeal.** WHEN the user appeals an UNRESOLVED or REGRESSION ruling THE SYSTEM SHALL re-try
    the card in a separate process with a held-out seed and a larger budget, and SHALL record
    both rulings; an appeal can never silently replace the original ruling.
2.8 THE court record SHALL be exportable as JSON with SHA-256 of every artefact, and re-running
    the same inputs SHALL give the identical record except timestamps (determinism test).
2.9 THE Court SHALL run before any card is revealed and SHALL NOT read sealed-card identity.

## R3 Autonomous Repair (search-based, deterministic, sandboxed)

**User story.** As a developer, when REVIVE blocks a release, I want it to propose the smallest
source edit that makes the port agree with the legacy program again, so that I can fix
regressions in minutes instead of hours.

3.1 WHEN a ruling is REGRESSION THE Repairer SHALL localise suspect lines using spectrum-based
    fault localisation (stdlib `sys.settrace`; Ochiai score) over the failing minimal
    counterexample and passing cases from the same run.
3.2 THE Repairer SHALL generate candidates only from a **generic** edit catalogue (comparison
    operator swaps, ±1 on integer literals, rounding-mode swaps, `int`/`Decimal`/`float`
    conversions, strip/rstrip/lstrip, slice bound ±1, boolean negation) applied to the top-k
    suspect lines; the catalogue SHALL NOT be derived from, or import, the mutant catalogues.
3.3 THE Repairer SHALL apply each candidate to a COPY of the port in a temporary directory and
    SHALL screen it against the counterexample and the golden tests only.
3.4 THE Repairer SHALL stop after N candidates or T seconds (defaults 200 / 120 s) and SHALL report
    `NO_REPAIR_FOUND` with the search statistics when nothing passes screening.
3.5 THE Repairer SHALL NOT read the mutant catalogue, card tables, sealed state, the canonical
    port's source, or any git history (AST import test + a runtime guard that refuses those paths).
3.6 THE Repairer SHALL NOT write to any repository file; output is a unified diff plus metadata.

## R4 Independent Reverification (the loop's acceptance gate)

**User story.** As an auditor, I want every repair checked by a process that did not produce it
and does not trust it, so that "repaired" means re-proven, not self-graded.

4.1 THE Reverifier SHALL run in a separate `python -I` process that receives only: the pair id, the
    patched port file, and a reverification seed set. It SHALL NOT receive the counterexample,
    the suspect lines, the candidate's rationale, or the Repairer's seed.
4.2 THE Reverifier SHALL accept a repair only if ALL hold: (a) every golden test passes; (b) full
    discovery on held-out seeds {41, 42, 43} (never used before 2026-11-29) finds no REGRESSION
    ruling; (c) the original counterexample (checked AFTER the decision, by the loop, not given
    to the Reverifier) now rules FAITHFUL or APPROVED_CORRECTION; (d) every case-file bundle
    still reproduces its recorded verdict for the canonical port; (e) the patch is ≤ 3 changed
    lines.
4.3 THE loop SHALL record one of `REPAIRED_AND_REVERIFIED`, `REPAIR_REJECTED` (with the failed
    clause), `NO_REPAIR_FOUND`, and SHALL never label a repair accepted without the Reverifier's
    signed result (SHA-256 of its JSON output plus the patched-port hash).
4.4 THE loop SHALL report, after reveal only, whether an accepted patch restores the original line
    exactly ("exact restore") or is a different edit that passes ("plausible alternative").
4.5 THE evaluation SHALL report the repair rate over all regression cards of both pairs, with
    every non-repair listed and explained; no card may be excluded after seeing results.

## R5 Unified experience

5.1 THE UI SHALL add, under the existing Release check, a "Court" view (docket, prosecution,
    defence, bench ruling, appeal) and a "Repair" view (suspect lines, candidate diff,
    reverification checklist with each clause PASS/FAIL), all labelled LIVE / REPLAY.
5.2 THE UI SHALL keep the four verdict colours and the release banner already shipped; no number
    is shown unless it comes from a run or an evidence file.
5.3 THE Copilot dossier SHALL be reachable from the pair selector and SHALL render at 360 px wide
    without horizontal scrolling.

## R6 Security

6.1 Hosted mode SHALL NOT accept code, patches, ledger edits or file paths from clients; repair and
    appeal run only on registered sealed-card ports, through the existing allowlist, locks
    (one heavy run at a time) and rate limits (repair counts as a challenge start).
6.2 Repair candidates and reverification SHALL run in temporary directories outside the repository,
    with `python -I`, a wall-clock timeout, a memory guard (refuse to start below 350 MB free,
    existing `--min-free-mb` pattern), and no network use (no socket import in worker code;
    test).
6.3 Temporary directories SHALL be deleted after each run; a test SHALL show no file under the
    repository changes during a full repair loop (hash snapshot before/after).
6.4 Exported court records and diffs SHALL contain no absolute user paths or personal data
    (existing redaction rule; test with the user-profile path pattern).
6.5 No model/LLM API keys SHALL be read or required by the product; Kiro credits are used only by
    the Kiro agent during development.

## R7 Provenance and honesty

7.1 Every task's commit SHALL state who implemented it (Kiro native agent via Kiro Crew, or Claude
    Code) and who reviewed it; Kiro-implemented commits SHALL reference the Kiro Crew session.
7.2 Missed defects, held cases, rejected experiments and failed reviews SHALL be recorded in
    `docs/BLIND-CHALLENGE.md` / this spec, never removed.
7.3 No claim of support for any language pair other than the registered ones.
