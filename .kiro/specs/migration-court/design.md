# Design — REVIVE Migration Court (integrated)

> **Provenance.** Drafted 2026-12-01 by **Claude Code**; implementer **Kiro's native agent**;
> reviewer Claude Code. Not implemented. Algorithms for Court/Repair/Reverify are in
> `../copilot-court-repair/design.md` §3–4 and are not repeated.

## 1. Architecture

```
                 ┌──────────────────────── development / demo time (Kiro credits only) ─────────────────────┐
 user question → │ Kiro agent ──MCP stdio──► revive_mcp/server.py ──► engine.* (read-only + 2 heavy jobs)    │
                 │    │   ▲                        │ results: {run_id, evidence_path, fingerprint,            │
                 │    │   └──── answers cite ──────┘          summary, untrusted_data}                       │
                 │    │ edit port / new module                                                              │
                 │    ▼                                                                                     │
                 │ PreToolUse hook revive-guard  ──exit 2──► blocked (protected path)                        │
                 │ PostFileSave hook revive-verify ──► scripts/hook_verify.py ──► evidence/hook-runs/*.json   │
                 └──────────────────────────────────────────────────────────────────────────────────────────┘
 product (no model):
  pair + port ─► Challenger (engine.discover, blind) ─► cases ─► Court (court.py) ─► release ruling
                                                                   │ REGRESSION
                                                                   ▼
                                     Repairer (sbfl.py + repair_ops.py, temp dir, ≤200 cand./120 s)
                                                                   │ ≤3 screened candidates
                                                                   ▼
                                     Reverifier (python -I, seeds 41–43, goldens, bundles,
                                                 correction preservation, ≤3-line patch) ─ sealed hash
                                                                   ▼
                                     Assurance report (assurance.py) ─► human approval (local only)
```

Independence boundaries (each enforced by an AST/import test):
Challenger ⟂ agent text; Repairer ⟂ mutants/cards/canonical port/git; Reverifier ⟂ Repairer,
SBFL, counterexample; Copilot tools ⟂ sealed card identity before reveal.

## 2. New files (only these; INV-1 files untouched)

| File | Purpose | Req |
|---|---|---|
| `revive_mcp/__init__.py`, `revive_mcp/server.py` | stdlib MCP stdio server (JSON-RPC 2.0, protocol `2025-06-18` or the version KAS offers in `initialize`) | R1, R9.2 |
| `revive_mcp/tools.py` | tool implementations; argument allowlists; `untrusted_data` wrapping | R1.2–1.4 |
| `.kiro/settings/mcp.json` | `{"mcpServers":{"revive":{"command":"python","args":["-E","-s","-m","revive_mcp.server"],"cwd":"."}}}` (KAS may mark workspace MCP "untrustedAsk": owner confirms once) | R1.1 |
| `.kiro/steering/copilot.md` | Copilot rules (R1.5) | R1.5 |
| `scripts/guard_scope.py` | PreToolUse guard; reads hook payload (stdin JSON — format captured in task A0) | R2 |
| `.kiro/hooks/revive-guard.json`, `.kiro/hooks/revive-verify.json` | KAS v1 hook files, **created by Kiro's `createHook` tool** | R2, R3.3 |
| `engine/court.py`, `engine/sbfl.py`, `engine/repair_ops.py`, `engine/repair.py`, `engine/reverify.py`, `engine/loop.py` | per CCR design | R4, R5 |
| `engine/assurance.py`, `ui/assurance.html` (template) | report JSON + HTML | R6 |
| `engine/copilot_fallback.py` | deterministic Q1–Q5 answers from evidence | R1.7 |
| `server.py` (additions only) | `GET /api/court?run=`, `POST /api/repair/start {run, case}`, `GET /api/repair/status?id=`, `GET /api/assurance?run=`, `GET /api/copilot/answer?run=&q=Q1..Q5`, local-only `POST /api/release/approve` | R1.7, R5, R6, R7 |
| `ui/seance.html` (additions + token re-skin) | Court / Repair / Copilot / Assurance views | R8 |
| `scripts/repair_all.py`, `scripts/build_static_replay.py` | evaluation runner; static REPLAY page for free hosting | R5.2, P0.2 |
| `tests/test_mcp.py`, `test_guard.py`, `test_court.py`, `test_repair.py`, `test_reverify.py`, `test_assurance.py`, `test_injection.py`, `test_independence.py` | | all |

## 3. Data contracts

* MCP tool result envelope:
  `{"run_id","evidence_path","code_fingerprint","generated_at","summary":{…numbers/enums only…},"untrusted_data":{…raw records/outputs…}}`.
* `revive.court/1`, `revive.repair/1`, `revive.reverify/1`: as CCR design §3; `revive.reverify/1`
  adds clause `corrections_preserved` (R5.3).
* `revive.assurance/1`:
  `{schema, pair, generated_at, hashes:{legacy, port, engine_fingerprint}, contract:[{rule, decision, exercised_cases}], runs:[{run_id, seeds, inputs_tested, rulings_by_kind}], counterexamples:[…], approved_corrections:[{rule, replay_shadow_sha256, byte_exact:true}], unresolved:[…], known_blind_spots:[…], repair:{status,…}|null, reproduce:[commands], limitations:[…], report_sha256}`.
* `approval/1`: `{run, assurance_sha256, decision, approver_label, note, at}`.

## 4. Copilot behaviour

* Kiro agent + MCP is the conversational layer. A typical investigation (demo beat):
  "Why is card 02 blocked?" → `run_card` → `try_case` → answer citing run id, the field `TOTAL`,
  legacy vs port values, "defence inadmissible: replay {D5} not byte-exact".
* Prompt-injection defence in depth: (1) envelope separates `untrusted_data`; (2) steering rule;
  (3) MCP server exposes no tool that writes rulings, ledgers or files; (4) the only heavy tools
  are idempotent re-runs; (5) R1.9 tests.
* Deterministic fallback (`copilot_fallback.py`): five templates filled from the court record and
  assurance data; unknown question → "Not available in deterministic mode".

## 5. Guard hook

KAS 0.66.33 (bundle inspected 2026-12-01): for `PreToolUse`, exit code **2** = block; exit 0 with
JSON stdout `hookSpecificOutput.permissionDecision` (e.g. `"ask"`) is also parsed. Guard logic:
extract every path-like argument from the payload; normalise (`os.path.realpath`); block if any is
outside the repo or matches INV-1; for shell tools block on any INV-1 path substring or on
`git push|git reset --hard|rm -rf|del /s`. Task A0 first installs a *logging-only* hook (exit 0) to
capture one real payload into `docs/reviews/A0-payload-sample.json` (redacted) before the guard is
written, so the parser is built against the real format, not a guess.

## 6. UI specification (Phase 5)

### 6.1 Tokens (re-skin through CSS variables only; no control removed)

| Token | Value | Use |
|---|---|---|
| `--bg` | `#020408` obsidian | page |
| `--surface` | `#070B14` enterprise navy | panels |
| `--surface-2` | `#0D1424` | raised cards |
| `--text` | `#E6EDF3` | body |
| `--muted` | `#9AA7B8` | secondary (check ≥ 4.5:1 on `--surface`) |
| `--accent` | `#14B8A6` telemetry teal | live telemetry, focus ring, links, FAITHFUL |
| `--gold` | `#D4AF37` brushed gold | APPROVED correction, approval, evidence seals |
| `--crimson` | `#E11D48` (text/icons) / `#9F1239` (banner fill, white text) | REGRESSION, BLOCK |
| `--amber` | `#F59E0B` | UNRESOLVED / HOLD |

All pairs must be checked with a contrast tool in task A6 (WCAG 2.2 AA: 4.5:1 text, 3:1 large
text and UI components); failing values are adjusted and the check output saved.

### 6.2 Journey (one page, five steps in the sticky nav)

1. **Select** pair + port (existing) → Copilot drawer offers Q1–Q5 (deterministic) or "Ask Kiro"
   instructions (local).
2. **Investigate** — existing trace + case views; Court tab shows docket, prosecution (crimson
   rail), defence (gold rail if admissible, grey "inadmissible — replay not byte-exact" otherwise),
   bench ruling with the standard of proof.
3. **Repair** — "Propose repair" (disabled unless ruling = REGRESSION); progress (localising →
   candidates N/200 → screening → reverifying seeds 41/42/43); suspect lines with Ochiai scores;
   unified diff; reverification checklist (golden, held-out seeds, bundles, corrections preserved,
   patch size) each PASS/FAIL with evidence link.
4. **Reverify / reveal** — after reveal: "exact restore" or "plausible alternative".
5. **Release** — banner (existing four states) + Assurance report button + local-only
   Approve/Reject form (approver label, note); hosted mode shows "Approval is local-only".

### 6.3 Interaction states and errors

| State | Display |
|---|---|
| idle / loading / running | skeleton rows; live progress with elapsed seconds; Cancel where the job supports it |
| busy (heavy lock held) | "Another verification is running — try again in ~N s" (429/409 from server) |
| rate-limited | message with retry time; no auto-retry loop |
| low memory | "Not started: less than 350 MB free" |
| NO_REPAIR_FOUND / REPAIR_REJECTED | neutral panel listing search stats or failed clauses — never styled as success |
| replay | REPLAY badge + evidence file + fingerprint; stale fingerprint → "recorded with different code — not shown" |
| network/server error | inline error with request id; previous result kept, marked stale |

### 6.4 Accessibility

Keyboard: all actions reachable by Tab, visible 2 px teal focus ring, Escape closes drawers;
`aria-live="polite"` for progress, `assertive` only for BLOCK; verdicts use icon + word
(✕ REGRESSION, ✓ FAITHFUL, ◆ APPROVED, ? UNRESOLVED); `prefers-reduced-motion` disables
animations; 360 px layout single-column; diff view horizontally scrolls inside its own box only;
tables have header scopes; colour never the sole carrier.

## 7. Test plan

| Area | Tests | Gate |
|---|---|---|
| MCP | handshake, tools/list exact set, argument allowlist rejections, envelope fields, no port bound | `tests/test_mcp.py` |
| Injection | instruction-like text in records/evidence lands only in `untrusted_data`; rulings unchanged | `tests/test_injection.py` |
| Guard | recorded payloads: protected edit blocked (exit 2), allowed edit passes, unparsable blocked, outside-repo blocked | `tests/test_guard.py` + live proof |
| Court | rulings == recorded verdicts on both recorded runs; determinism | `tests/test_court.py` |
| Repair/Reverify | SBFL toy; catalogue round-trip; no repo writes (hash snapshot); correction preservation rejects a patch that breaks an approved fix; ≤3 attempts | `tests/test_repair.py`, `test_reverify.py` |
| Independence | AST import bans (Challenger, Repairer, Reverifier, MCP before reveal) | `tests/test_independence.py` |
| Assurance | all sections present; "not run" when missing; redaction; hash stable | `tests/test_assurance.py` |
| Hosted | approve route 404; no code/path inputs | `tests/test_hosted.py` (extend) |
| Regression | full existing suite (292) + challenge re-run both pairs: verdicts unchanged, 0 false alarms | `pytest -q`; `scripts/challenge_all.py` |
| e2e | card → court → repair → reverify → report on real server | `scripts/e2e_check.py` (extend) |
| UI | 360 px, keyboard pass, contrast output saved | Claude browser check |

Memory rule: one heavy process at a time (8 GB laptop).
