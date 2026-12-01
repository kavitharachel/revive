# Tasks — REVIVE Migration Court (two paths)

> **Provenance.** Drafted 2026-12-01 by **Claude Code**. **Implementer: Kiro's native agent.**
> **Reviewer: Claude Code** (`docs/reviews/<task>.md`, PASS / CHANGES REQUESTED). Nothing is done.
> Tick only when Kiro's commit exists and the review says PASS.
> Before each task: `git diff --stat pre-kiro-agent-switch -- cobol/invoice.cob cobol/invoice.exe python/invoice.py fuzz/legacy_switches.py golden evidence/casefiles pairs/js_pricing/legacy pairs/js_pricing/golden` is empty.
> After each task: `python -m pytest -q` passes. One heavy process at a time.
> Schedule (IST): feature freeze **4 Dec 20:00**; deadline 5 Dec 03:30 (4 Dec 2 pm PT).

Priority = competitive impact ÷ implementation risk. Credit estimates are not given (no basis).

## Path A — minimal, high impact (stop where time runs out)

> **Execution order changed 2026-12-01 (owner request):** A2 (Copilot MCP) runs first as **K1**, then
> A0 hooks (K2), A1 (K3), A3 (K4), A4 (K5), A5 (K6), A6 (K7), A8 (K8). Exact prompts:
> `docs/KIRO-EXECUTION-PROMPT.md`. A7 (static replay site) was built by Claude Code on 2026-12-01
> at the owner's request (`scripts/build_site.py`, `site/`) and is **not** Kiro work.

- [ ] **A0 Kiro environment and hooks** (R2, R3.3, R10) — *impact: Stage 1 / Kiro criterion; risk: low*
  - Session rooted at `revive`; read-only check prompt (KIRO-HOOK-PLAN step 3).
  - Kiro creates a logging-only PreToolUse hook; captures one payload (redacted) to
    `docs/reviews/A0-payload-sample.json`; then deletes the logging hook.
  - Kiro writes `scripts/guard_scope.py` + `tests/test_guard.py`; creates
    `.kiro/hooks/revive-guard.json` and `.kiro/hooks/revive-verify.json` with `createHook`.
  - *Done when:* (1) Kiro's attempted edit of `golden/` is blocked and `git diff` is empty;
    (2) a Kiro edit to `server.py` (comment, then removed) produces
    `evidence/hook-runs/hook-*-kiro-hook.json`; (3) Kiro Crew usage log shows KAS credits > 0.
- [ ] **A1 Court** (R4) — *impact high; risk low*
  - `engine/court.py`, `tests/test_court.py`, `GET /api/court`.
  - *Done when:* rulings equal recorded verdicts on all 43 cards (re-run), determinism test passes.
- [ ] **A2 MCP server** (R1.1–1.4, R9.2–9.3) — *impact high (Kiro + Copilot); risk medium*
  - `revive_mcp/`, `.kiro/settings/mcp.json`, `tests/test_mcp.py`.
  - *Done when:* Kiro lists the tools and answers "Why is COBOL card 02 blocked?" citing a run id
    produced by `run_card` in that session (transcript excerpt saved in `docs/reviews/A2.md`).
- [ ] **A3 Assurance report** (R6) — *impact high; risk low*
  - `engine/assurance.py`, HTML template, `GET /api/assurance`, `tests/test_assurance.py`.
  - *Done when:* report for one COBOL and one JS run has every section (or "not run"), no absolute
    paths, stable hash.
- [ ] **A4 Copilot guard-rails + fallback** (R1.5–1.9) — *impact medium; risk low*
  - `.kiro/steering/copilot.md`, `engine/copilot_fallback.py`, `GET /api/copilot/answer`,
    `tests/test_injection.py`.
  - *Done when:* injection tests pass; Q1–Q5 answered from evidence with the "no AI" label.
- [ ] **A5 Repair + independent reverification** (R5) — *impact very high; risk high → cut first*
  - `engine/sbfl.py`, `repair_ops.py`, `repair.py`, `reverify.py`, `loop.py`, `scripts/repair_all.py`,
    tests incl. correction preservation and no-repo-writes.
  - *Done when:* `repair_all.py` has run on **every** regression card of both pairs and
    `evidence/repair-loop-<pair>-<UTC>.json` lists repaired / rejected / none with reasons;
    numbers published as they are, including if low.
  - *Time box:* if not PASS by **3 Dec 23:59 IST**, stop; record what exists as "not shipped".
- [ ] **A6 UI** (R8) — *impact high (video); risk medium*
  - Token re-skin + Court / Repair (only if A5) / Copilot / Assurance views; 360 px; keyboard;
    contrast output saved. No existing control removed (e2e 26/26 still passes).
- [ ] **A7 Free hosting artefact** — *impact critical; risk low*
  - `scripts/build_static_replay.py` → `site/` static REPLAY of recorded runs, court records and
    assurance reports (no live execution; labelled REPLAY). Publishing to GitHub Pages needs owner
    approval and a public repo.
- [ ] **A8 Evidence + docs** (R10) — README, `docs/KIRO_USAGE.md` (sessions, credits, hook files),
  `docs/BLIND-CHALLENGE.md` unchanged numbers unless re-run, demo script; fresh-clone check by Claude.

## Path B — full version (only if Path A is PASS by 3 Dec 12:00 IST and credits remain)

- [ ] B1 Appeal (CCR-R2.7).
- [ ] B2 Claims-based release experiment for M21/JM12 (CCR-R2.6 gate: 0 false alarms on seeds 2026
      and 7, both pairs; else recorded as rejected).
- [ ] B3 Deterministic dossier + ledger proposals (CCR-R1).
- [ ] B4 Business-impact view (money deltas per run, sample-labelled).
- [ ] B5 Browser-live JS pair (Node-free: legacy JS in the browser, Python port in Pyodide pinned
      from jsDelivr) on the static site.
- [ ] B6 Hypothesis property tests (owner approval for the dev dependency).
- [ ] B7 Spec→test→evidence traceability matrix.
- [ ] B8 Linux verification on a free GitHub Actions runner (public repo; owner approval).

## Review checklist (Claude, every task)

1. Diff touches only files the task names; INV-1 files unchanged (command above).
2. Claude re-runs the task's gate commands; outputs pasted verbatim.
3. Independence/AST and injection tests pass; no network or model calls added.
4. Every displayed number traces to an evidence file from a run.
5. Commit trailer `Implemented-by: Kiro native agent (Kiro Crew session <id>)`, `Reviewed-by: Claude Code`.
6. Verdict PASS / CHANGES REQUESTED with failing evidence, returned to Kiro as a prompt.
