# Tasks — Migration Copilot, Migration Court, Autonomous Repair & Independent Reverification

> **2026-12-01: superseded as the task list by `../migration-court/tasks.md`** (Path A / Path B).
> This spec's requirements and design (R2–R4, algorithms) remain normative and are referenced
> there as CCR.

> **Provenance.** Task list drafted 2026-11-29 by **Claude Code**. **Implementer: Kiro's native
> agent** (Kiro Crew, KAS backend). **Reviewer: Claude Code** (design.md §8). Nothing below is done.
> Tick a box only when Kiro's commit exists AND `docs/reviews/<task>.md` says PASS.
>
> Before every task: protected files unchanged (`git diff --stat pre-kiro-agent-switch -- cobol/invoice.cob cobol/invoice.exe python/invoice.py fuzz/legacy_switches.py golden evidence/casefiles` is empty).
> After every task: `python -m pytest -q` passes; one heavy process at a time.

## Phase 0 — Kiro environment (owner + Claude, no feature code)

- [ ] 0.1 Credits available; `kirocrew doctor` shows `kas (in use)`; one read-only test chat succeeds
      and Kiro Crew's usage log records provider `acp`/KAS with credits > 0. *(Claude verifies)*
- [ ] 0.2 Session rooted at the REVIVE folder; Kiro reads `.kiro/steering` and this spec.
      (`docs/KIRO-HOOK-PLAN.md` steps 1–3)
- [ ] 0.3 Kiro creates the KAS-format hook `.kiro/hooks/revive-verify.json` with its own
      `createHook` tool; a Kiro edit to a watched non-protected file makes it fire and writes
      `evidence/hook-runs/hook-*-kiro-hook.json`. (`docs/KIRO-HOOK-PLAN.md` steps 4–6) — R7.1

## Phase 1 — Migration Court (verdict-preserving first)

- [ ] 1.1 `engine/court.py`: docket entry, prosecution/defence records from existing case files,
      bench mapping to rulings, `release_ruling`. — R2.1–2.5, 2.8, 2.9
      *Done when:* `tests/test_court.py` proves rulings equal the recorded verdicts on every card of
      `evidence/challenge-results-20261129T014856Z.json` and
      `evidence/challenge-results-js-python-20261128T133102Z.json` (re-run, not copied), and the
      determinism test passes.
- [ ] 1.2 Appeal: separate-process re-trial with held-out seed + larger budget; both rulings kept.
      — R2.7. *Done when:* appeal of a held card (M19 or JM3) produces a second record and the
      first is unchanged.
- [ ] 1.3 Refusal-obligation experiment behind `REFUSAL_OBLIGATION` flag. — R2.6.
      *Done when:* both pairs × seeds 2026 and 7 run with the flag on; result table (caught,
      false alarms) recorded in `docs/BLIND-CHALLENGE.md`; flag enabled ONLY if 0 false alarms;
      otherwise left off and the rejection recorded. Either outcome is acceptable; hiding it is not.

## Phase 2 — Migration Copilot

- [ ] 2.1 `engine/copilot.py` dossier: mined behaviours with source lines; ledger rules with
      evidence counts; "untested" flags. — R1.1, 1.2, 1.7
- [ ] 2.2 Ledger proposals in state PROPOSED from uncovered discrepancies; local-only accept action
      that records approver + time; never auto-applied; absent in hosted mode. — R1.3, 1.4
- [ ] 2.3 Evidence-linked checklist. — R1.5
- [ ] 2.4 Independence AST test for Copilot. — R1.6

## Phase 3 — Autonomous repair

- [ ] 3.1 `engine/sbfl.py` (stdlib tracer, Ochiai) + unit test on a toy program with a known bug.
      — R3.1
- [ ] 3.2 `engine/repair_ops.py` generic catalogue + per-op AST round-trip tests; a test that the
      module imports nothing from `mutations/` or `pairs/*/mutants.py`. — R3.2, 3.5
- [ ] 3.3 `engine/repair.py`: temp-dir copy, screening against counterexample + goldens, budget
      stop, `NO_REPAIR_FOUND` stats; repo hash snapshot unchanged test. — R3.3, 3.4, 3.6, 6.3
- [ ] 3.4 The loop materialises a sealed port into a temp file WITHOUT exposing its card identity to
      the Repairer (the Repairer receives a path and a case only). — R3.5, 2.9

## Phase 4 — Independent reverification and the loop

- [ ] 4.1 `engine/reverify.py` worker (`python -I`, job JSON without counterexample/suspects);
      clauses (a), (b), (d), (e); sealed result hash. — R4.1, 4.2
- [ ] 4.2 `engine/loop.py`: Court → Repair → Reverify → clause (c) after sealing → status; evidence
      file `evidence/repair-loop-<pair>-<UTC>.json`. — R4.3
- [ ] 4.3 `scripts/repair_all.py` per-card runner (resume, fingerprint, memory guard); run on every
      regression card of both pairs; report repaired / rejected / none + exact-restore vs
      alternative after reveal. — R4.4, 4.5
- [ ] 4.4 Independence AST test: Reverifier imports nothing from Repairer, SBFL, mutants, cards.

## Phase 5 — Experience and security

- [ ] 5.1 Server routes (allowlisted, `{run}` ids only, heavy lock, rate limit) + hosted tests that
      code/paths/patches are refused. — R6.1
- [ ] 5.2 Worker hardening: reduced env, timeouts, memory guard, no-network AST test, redaction
      test. — R6.2–6.4
- [ ] 5.3 UI: Court panel, Repair panel with reverification checklist, Copilot drawer; 360 px
      check; LIVE/REPLAY labels. — R5
- [ ] 5.4 e2e: card → court → repair → reverify → reveal on the real server; Linux gate smoke.

## Phase 6 — Evidence and submission material

- [ ] 6.1 Property-based tests (needs owner approval to add `hypothesis` as a dev dependency).
- [ ] 6.2 Update README, `docs/UNIVERSAL-ENGINE.md`, `docs/KIRO_USAGE.md` (what Kiro implemented,
      with session ids and credit use), demo script (< 3 min), competitive table re-checked.
- [ ] 6.3 Fresh clone: full suite, gate, hook check; Claude's final review.

## Review checklist Claude applies to every task (copied into each `docs/reviews/<task>.md`)

1. Diff touches only the files the task names; protected files unchanged.
2. Gate commands re-run by Claude, outputs pasted verbatim.
3. Independence/AST tests pass; no new network or model calls.
4. Numbers in docs/UI trace to an evidence file produced by a run.
5. Provenance line in the commit names Kiro's session; no Claude work attributed to Kiro and vice versa.
6. Verdict: PASS or CHANGES REQUESTED (with the failing evidence), sent back to Kiro as a prompt.
