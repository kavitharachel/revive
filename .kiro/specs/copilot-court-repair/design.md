# Design — Migration Copilot, Migration Court, Autonomous Repair & Independent Reverification

> **Provenance.** Drafted 2026-11-29 by **Claude Code** for implementation by **Kiro's native agent**
> (Kiro Crew, KAS backend). Not implemented. Requirement ids refer to `requirements.md`.

## 1. Principle: generate, then distrust

```
                    MIGRATE                     DISCOVER / ADJUDICATE                 REPAIR → REVERIFY
 legacy source ─► Copilot dossier ─►  engine.discover ─► Court (prosecution,  ─► Repairer ─► patch ─► Reverifier
 (mined rules)    + ledger proposals   (blind, run_port)   defence, bench,         (SBFL +          (separate python -I,
                  (human approves)                         appeal, release)        generic edits)    held-out seeds 41–43)
                                                                                          ▲                │
                                                                                          └── rejected ◄───┘
```

Each stage is a separate module with a narrow input. No stage grades its own output: the Court
re-derives verdicts from the real outputs; the Reverifier never sees why a patch was made.

## 2. Module layout (new files only; existing engine files change only where noted)

| File | Purpose | Reqs |
|---|---|---|
| `engine/copilot.py` | `dossier(pair) -> dict`, `propose_rule(case) -> dict`, `checklist(dossier) -> list` | R1 |
| `engine/court.py` | `open_docket(cases, pair) -> list`, `try_case(entry) -> dict`, `release_ruling(rulings)`, `appeal(pair, card_id, seed, budget)` | R2 |
| `engine/sbfl.py` | stdlib `sys.settrace` line spectra; Ochiai ranking | R3.1 |
| `engine/repair_ops.py` | generic edit catalogue (AST-based where possible, token-based for JS) | R3.2 |
| `engine/repair.py` | `repair(pair, port_path, case, budget) -> {status, diff, stats}` (temp-dir only) | R3 |
| `engine/reverify.py` | worker entry point run as `python -I engine/reverify.py <job.json>` | R4 |
| `engine/loop.py` | orchestrates Court → Repair → Reverify; writes `evidence/repair-loop-<pair>-<UTC>.json` | R4.3–4.5 |
| `scripts/repair_all.py` | per-card subprocess runner (same pattern as `challenge_all.py`: atomic JSON, fingerprint, `--resume`, `--min-free-mb 350`) | R4.5 |
| `server.py` | add allowlisted routes `GET /api/copilot/dossier?pair=`, `POST /api/court/appeal {run}`, `POST /api/repair/start {run}`, `GET /api/repair/status?id=`; reuse `_HEAVY_LOCK` + rate limit | R5, R6 |
| `ui/seance.html` | Court and Repair panels inside the Release check; Copilot dossier drawer | R5 |
| `pairs/*` adapters | optional `repair_hints()` — **must stay generic** (e.g. which file is the port, comment syntax), never mutant-derived | R3.2 |

`engine/verdict.py` is NOT edited for R2.4; the refusal-obligation rule (R2.6) lives in
`engine/court.py` behind a flag `REFUSAL_OBLIGATION = False` until R2.6's gate passes.

## 3. Data contracts

**Docket entry / court record (`revive.court/1`)**
```json
{"docket": "COBOL-2026-card-02-c1", "pair": "cobol-python", "input_sha256": "…",
 "counterexample": ["…records…"], "legacy": {"sha256": "…", "lines": ["…"]},
 "port": {"sha256": "…", "lines": ["…"]}, "money_deltas": [{"field": "TOTAL", "legacy": "…", "port": "…"}],
 "rules_triggered": ["D5"],
 "prosecution": [{"fact": "no declared rule covers the TOTAL difference"}, {"fact": "replay {D5} did not reproduce legacy output"}],
 "defence": [{"switches": ["NUMVAL_LENIENT"], "shadow_sha256": "…", "byte_exact": false}],
 "ruling": "REGRESSION", "standard": "byte-exact replay required for APPROVED_CORRECTION",
 "appeals": [], "engine_verdict": "PORT_DEFECT"}
```
`ruling` must equal the mapping of `engine_verdict` (R2.4) unless the R2.6 flag is on.

**Repair result (`revive.repair/1`)**: `status`, `diff` (unified, repo-relative paths), `suspect_lines`
(top-k with Ochiai scores), `candidates_tried`, `seconds`, `catalogue_version`.

**Reverifier job/result (`revive.reverify/1`)**: job = `{pair, patched_port_sha256, patched_port_path, seeds}`;
result = `{clauses: {golden, heldout_no_regression, bundles, patch_size}, accepted, result_sha256}`.
Clause (c) of R4.2 is checked by `engine/loop.py` after the result is sealed.

## 4. Algorithms

* **SBFL (R3.1).** Run the port in-process under `sys.settrace`, restricted to the port file, on
  the failing counterexample (1 run) and up to 30 passing cases from the same discovery run. Score
  each executed line with Ochiai `ef / sqrt(F * (ef + ep))`. Ties broken by line number.
  JavaScript ports are Python ports too (both targets are Python), so one tracer suffices.
* **Edit catalogue (R3.2).** Python AST transforms on the suspect line only: `Lt↔LtE`, `Gt↔GtE`,
  `Eq↔NotEq`, integer constant ±1, `ROUND_HALF_UP↔ROUND_HALF_EVEN↔ROUND_DOWN`, wrap/unwrap
  `Decimal(...)`/`int(...)`, `.strip()↔.rstrip()↔.lstrip()`, slice bound ±1, `not` insertion /
  removal. Candidates are ordered by suspect rank, then catalogue order (deterministic).
* **Screening (R3.3).** A candidate passes screening if the counterexample's comparison is
  FAITHFUL or the case file rules APPROVED_CORRECTION, and all goldens pass. Uses the existing
  case-file builder against the real legacy runtime.
* **Reverification (R4.2).** Full `engine.discover` per seed in {41, 42, 43} with the pair's
  default plan; Court rulings on every case; bundle re-check reuses `scripts/linux_gate.py`'s
  bundle logic for the COBOL pair and the JS golden check for the JS pair.

## 5. Competitive differentiation

### Against NecroSpec Studio (closest match found for "NecroSpec"; repo
`hariomkushwaha-tx/NecroSpec-Studio`, read 2026-11-29; "NecroSpec AI" itself was not found)

| | NecroSpec Studio (as described in its README) | REVIVE with this spec |
|---|---|---|
| Category | Frankenstein + Costume Contest | Resurrection |
| What it produces | web components synthesised from a node graph (deterministic compiler, optional Gemini) | verified migration decisions: rulings, minimal counterexamples, repairs |
| Ground truth | none stated beyond `npm run lint/build` and a preview | the **real legacy runtime** (GnuCOBOL binary, Node.js) on every case |
| Verification of generated code | not stated | independent Reverifier on held-out seeds; repair accepted only with signed result |
| Measured accuracy | not stated | blind 43-card challenge, 0 false alarms, misses published |
| Kiro usage stated | spec, steering, one build hook | specs, steering, KAS-format hooks firing a forensic re-check, Kiro Crew native agent implementing this spec (to be shown live) |

Message for judges: *NecroSpec generates; REVIVE proves.* Where NecroSpec trusts a build, REVIVE
trusts nothing until the dead program testifies. Do not claim anything about NecroSpec beyond its
README; re-check it before the submission text is written.

### Against COBOL Coroner (inspected 2026-11-22, not re-checked)
Coroner treats COBOL as always right; REVIVE's Court admits a defence only with byte-exact
replay, and the repair loop turns a ruling into a re-proven fix — neither exists in Coroner as
inspected.

### What this adds that judges can see in < 3 minutes (Presentation criterion)
1. Sealed card → Court docket with prosecution/defence → BLOCK.
2. "Repair" → suspect line highlighted → 1-line diff → Reverifier checklist turns green on seeds
   it never saw → reveal shows "exact restore".
3. Copilot dossier showing an "untested" rule — honest gaps on screen.

## 6. Security design (R6)

* Threat model: hosted demo on the public internet; attacker controls HTTP requests only.
  Assets: host, repository, other users' runs, cost. No user-supplied code or files are accepted.
* Controls: route allowlist (existing), JSON bodies with `{run}` ids only, server resolves the port
  from its own deck; one heavy job (`_HEAVY_LOCK`); repair counts toward the per-client
  challenge limit (6 / 10 min); jobs time-boxed (120 s repair, 300 s reverify); temp dirs via
  `tempfile.mkdtemp()` outside the repo, deleted in `finally`; workers `python -I`, cwd = temp
  dir, environment reduced to PATH/SYSTEMROOT/TEMP and COB_* runtime vars; no imports of
  `socket`, `urllib`, `http.client`, `subprocess` in repair/reverify worker code except the
  existing oracle launcher (AST test).
* Output hygiene: diffs and records carry repo-relative paths only; redaction test for the
  user-profile path pattern.
* Supply chain: no new runtime dependencies. `hypothesis` (property-based tests) is a dev-only
  dependency added only with owner approval.

## 7. Test strategy

| Level | What | Gate |
|---|---|---|
| Unit | SBFL ranking on a toy program; each catalogue op round-trips via AST; release-ruling table; proposal never auto-applied | `pytest -q` |
| Property-based (Kiro PBT; needs `hypothesis`, owner approval) | Court determinism (same inputs → same record); `release_ruling` monotonic (adding a REGRESSION never lowers severity); repair never writes inside the repo; Reverifier result independent of job field order | `pytest -q tests/test_pbt_*.py` |
| Blindness / independence (AST) | Copilot, Repairer, Reverifier import nothing from `mutations/`, `pairs/*/mutants.py`, card tables, sealed state; Reverifier job has no counterexample field | `tests/test_independence.py` |
| Regression of verdicts | Court rulings == recorded verdicts on all cards of the two recorded runs (R2.4) | must pass before UI work |
| False-alarm control | approved + equivalent cards never BLOCK; R2.6 enabled only at 0 false alarms on seeds 2026 and 7 | `scripts/challenge_all.py` both pairs |
| Repair evaluation | all regression cards of both pairs, held-out seeds 41–43 for reverification; report repaired / rejected / none with reasons; exact-restore vs alternative after reveal | `scripts/repair_all.py`; evidence JSON |
| Security | hosted routes refuse code/paths; temp cleanup; repo hash snapshot unchanged after a loop; no network imports | `tests/test_hosted.py` + new tests |
| End-to-end | real server: card → court → repair → reverify → reveal | extend `scripts/e2e_check.py` |
| Platform | Linux gate extended with one repair-loop smoke per pair | `scripts/linux_gate.py` |

Memory rule (8 GB laptop): one heavy process at a time; card runners are per-card subprocesses;
never run the suite concurrently with a full challenge or repair run.

## 8. Implementation and review protocol

* **Implementer:** Kiro's native agent in Kiro Crew (KAS backend), session rooted at the REVIVE
  folder (see `docs/KIRO-HOOK-PLAN.md`). One task per session turn group; commit per task with
  "Implemented-by: Kiro native agent (Kiro Crew session <id>)".
* **Reviewer:** Claude Code, after each task: read the diff, run the task's gate commands, run the
  independence/AST tests, check protected-file hashes, and write `docs/reviews/<task>.md` with
  PASS / CHANGES REQUESTED and the exact outputs. Claude does not write the feature code; review
  findings go back to Kiro as a prompt.
* A task is DONE only when Kiro's commit exists, Claude's review says PASS, and the gate output is
  saved.
