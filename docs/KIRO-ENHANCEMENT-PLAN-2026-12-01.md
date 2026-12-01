# REVIVE competitive enhancement package — for native Kiro execution (2026-12-01)

Prepared by **Claude Code**. Nothing in this package implements a reserved Kiro task. Product code
(`engine/`, `server.py`, `ui/`, `pairs/`) is unchanged. Fallback: tag `fallback-2026-12-01`
(`0acd141`, public, Pages + Linux gate green) and a full `git bundle` in `%USERPROFILE%\.kiro\crew\backups\`.

Contents: §1 execution plan and dependencies · §2 GUI specification · §3 G1 fix and regression tests ·
§4 M21 / JM12 investigation · §5 deterministic demo session · §6 three GUI concepts ·
§7 minimum Kiro work and credit paths · §8 exact first prompt.

---

## 1. Native Kiro execution plan

Order = demonstrable impact per credit, then dependency. Every task: one prompt, Kiro's own agent,
common rules from `docs/KIRO-EXECUTION-PROMPT.md`, Claude review in `docs/reviews/<task>.md` before the
next prompt. A task is done only when its acceptance criteria are shown **by commands run in that
session** and the review says PASS.

```
K1 Copilot MCP ──┬──► K7c Command Center layout (uses K1 transcript + K5 for the sidebar)
                 │
K7a G1 fix ──────┼──► K7b verdict colours + tokens (AA) ──► K7c
                 │
K2 hooks ────────┘ (independent; best recorded after K1 so the guard protects K7 edits)
K3 Court records ──► K7c Court panel        K5 deterministic Q&A ──► K7c sidebar (no-AI mode)
```

| # | Task | Depends on | Acceptance criteria (all must be shown) | Path |
|---|---|---|---|---|
| **K1** | Evidence-grounded Copilot over MCP (`revive_mcp/`, 5 tools, steering, injection tests) | — | (1) `pytest -q` passes incl. `tests/test_mcp.py`, `tests/test_injection.py`; (2) `tools/list` returns exactly 5 tools; (3) hostile requests (unknown tool, `../x`, seed −1, path in run_id) → JSON-RPC errors; (4) in the Kiro session: `run_card("cobol-python","15",2026)` then `get_case` → answer quotes the run_id and the money rows; verdict equals `python scripts/challenge_all.py --only M8`; (5) no sealed identity in any pre-reveal result; (6) `docs/reviews/K1-transcript.md`; (7) protected-file diff empty | limited |
| **K7a** | G1: JS reveal prints "undefined" + regression tests (§3) | — | `tests/test_ui_static.py` fails before the fix and passes after (shown); e2e 26/26; JS approved-card reveal shows the J2 legacy behaviour text | limited |
| **K2** | Kiro-created hooks: PreToolUse guard (exit 2) + file-save verify | — | (1) Kiro's attempt to append to `golden/output_basic.txt` is blocked, `git diff` empty; (2) edit/revert of `server.py` produces `evidence/hook-runs/hook-*-kiro-hook.json`; (3) `tests/test_guard.py` passes; (4) Kiro usage log shows KAS credits for the session | limited |
| K7b | Verdict colours + labels on played cards (G2), AA tokens (G3, G8, G10) | K7a | computed contrast ratios printed (text ≥ 4.5:1, UI borders ≥ 3:1 for inputs); played cards show icon + label + colour; e2e 26/26 | limited if credits remain |
| K3 | Migration Court records + `try_case` MCP tool | K1 | rulings equal recorded verdicts on all 43 cards (re-run); determinism test | full |
| K5 | Deterministic evidence Q&A (no AI) Q1–Q5 + route | K1 (shared envelope) | answers only from evidence files, labelled "no AI"; injection tests | full |
| K7c | Command Center layout (§2, concept A): decision bar, docket, Court panel, source vs target, activity timeline, impact, Copilot sidebar | K7b, K3, K5 | every existing control id kept; e2e 26/26; 360 px no horizontal overflow; keyboard path through docket → case → reveal; screenshots | full |
| K4 | Assurance report | K3 | report for one COBOL and one JS run; no absolute paths; stable hash | full |
| K6 | Contract-conformance experiment for JM12/M21 (§4) | K3 | pre-registered protocol followed; results published whatever they are | full, time-boxed |
| K8 | Docs, KIRO_USAGE, fresh-clone check | all | README + Devpost reflect only what passed review | either |

Cut order if time runs out: K6 → K4 → K7c (keep K7b) → K5 → K3. Never cut K7a.

## 2. Premium GUI specification (target: concept A, §6)

**Tokens** (computed WCAG contrast on panel `#0D1424`): background obsidian `#020408`, surfaces navy
`#070B14` / panel `#0D1424` / raised `#131C30`; text `#E6EDF7` (15.6:1), muted `#9AA8BD` (7.6:1),
faint `#7C8AA0` (5.3:1 — minimum for any text); telemetry teal `#14B8A6` (7.4:1) / `#2DD4BF`;
restrained gold `#D4AF37` (8.7:1) for approved/declared only; crimson `#F43F5E` (5.0:1) text and
`#9F1239` fill (white 8.0:1) for blocked; amber `#F59E0B` for held. Borders `#2E3F5F` decorative,
`#4A5F85` for inputs/controls (≥ 3:1 non-text). Fonts: system sans for prose, monospace only for
data, code, ids. Body ≥ 15 px; data ≥ 12.5 px; line height 1.5.

**Verdict system — persistent, never colour alone:**

| Verdict | Colour | Icon | Label (always printed) |
|---|---|---|---|
| FAITHFUL | teal `#2DD4BF` | ✓ | FAITHFUL |
| APPROVED DIVERGENCE | gold `#D4AF37` | ◆ | APPROVED |
| PORT DEFECT | crimson `#F43F5E` | ✕ | PORT DEFECT |
| UNRESOLVED | amber `#F59E0B` | ? | HELD FOR REVIEW |
| Missed (after reveal only) | crimson dashed outline | ◆ + "MISSED" | MISSED (published) |

Same mapping in card grid, docket, decision bar, tables, timeline dots and the replay site.

**Layout (≥ 1100 px):** three columns — left rail 236 px (pair switch, session docket, views,
legend), centre (Court), right Copilot 360 px; release-decision bar sticky on top.
**Tablet (720–1100 px):** rail collapses to a top tab row; Copilot becomes a bottom panel.
**Phone (< 720 px):** single column; decision bar wraps (state + counts); Court sections stack;
code/tables scroll inside their panel (never the page); Copilot is a sticky bottom sheet (≤ 46 vh).
Verified in the concept at 390 px (`docs/screenshots/design-concept-a-mobile-390.png`).

**Components**
1. *Release-decision bar* — state from this session's played cards only: BLOCKED if any PORT DEFECT;
   HOLD if any UNRESOLVED and no defect; READY FOR HUMAN APPROVAL if all FAITHFUL/APPROVED. Counts
   with verdict badges; "false alarms 0" only from recorded evidence, labelled REPLAY. `aria-live=polite`.
2. *Copilot sidebar* — two honest modes, labelled: **Kiro session** (shows the K1 transcript: question,
   tool calls with arguments, answer with run_id citations — replayed, not live) and **Evidence Q&A
   (no AI)** (K5 deterministic answers). No paid model, no API key. Untrusted record text rendered as
   data in a distinct monospace block.
3. *Migration Court* — case header (verdict, LIVE badge, runtime, shrink), source vs target, minimal
   counterexample, money table (printed values), ruling, counterfactual replay table (switch set,
   match yes/no, shadow SHA-256), actions (download bundle; Appeal = B1, hidden until built).
4. *Source vs target* — legacy and port side by side from `/api/pair/source`; the changed line
   highlighted **only after the verdict** (sealed builds must not leak); line numbers; horizontal scroll.
5. *Agent activity timeline* — the real event stream from `/api/challenge/status` (time, step, detail);
   red dot for the verdict step; never synthesised.
6. *Business impact* — per case: printed legacy vs port for each money field, bar + exact numbers,
   "this case only, not an estimate for a portfolio"; recorded totals marked REPLAY.
7. *Mode labels* — LIVE / REPLAY / CONCEPT badges on every panel that shows numbers.

**Accessibility:** WCAG 2.2 AA contrast (above); focus ring 2 px teal on all interactive elements;
card grid is a list of buttons with `aria-label="Sealed card 15, played, PORT DEFECT"`; live regions
for progress; no information by colour alone; `prefers-reduced-motion` disables animation.

## 3. G1 — JavaScript "undefined" field: fix and regression tests (for K7a)

*Root cause (verified):* `ui/seance.html:1788` renders `e.cobol_behaviour` and the COBOL ledger key
names; `pairs/js_pricing/ledger.json` uses `legacy_behaviour` and `source_lines`. Visible in
`docs/screenshots/app-js-card-approved-J2.jpg`.

*Fix:* `${esc(e.cobol_behaviour ?? e.legacy_behaviour)}` (and `cobol_lines ?? source_lines` wherever
used); prefer a neutral label "Legacy behaviour".

*Regression tests (`tests/test_ui_static.py`):*
1. Extract every `e.<field>` the reveal-ledger template reads; assert each exists in **both** ledgers
   or has a `??` fallback present in the template (fails today on `cobol_behaviour`).
2. Render test via the real server: play one JS FIX card through `/api/challenge/*` in-process, take
   the reveal JSON, and assert no ledger entry would render the string "undefined" (evaluate the
   field lookups in Python mirroring the template's fallbacks).
3. Same for one COBOL FIX card (no change in output — guards against breaking COBOL).

## 4. M21 and JM12 — why they were missed, and an improvement plan

Evidence: `evidence/challenge-results-20261129T014856Z.json` (M21),
`evidence/challenge-results-js-python-20261128T133102Z.json` (JM12), re-confirmed today by
`evidence/demo-rehearsal-*-20261201T0616*.json` and the 0.1-CPU probe.

**JM12 — "prices with three decimals accepted".** Found at case 175 (structure strategy), minimised
to `O,0,C,1,0` / `L,S,0,5.555`. Rules detected in the input: **J3** (REFUSE_INPUT — prices must have ≤ 2
decimals). Counterfactual replay found that re-creating **J1** (float money) reproduces the legacy
report byte for byte (legacy 5.55, port 5.56), so `forensic_verdict` returned APPROVED_DIVERGENCE.
*Mechanism:* the refusal check in `engine/verdict.py` (PROVEN branch) only inspects the **causal**
rules; it does not check that an input which triggers a REFUSE_INPUT rule was actually refused.
*General fix (ledger semantics, not card-specific):* "if any **detected** rule is REFUSE_INPUT and the
port did not refuse the record, the release violates its declared contract → PORT_DEFECT".
*Risk:* rule detection that over-triggers (e.g. the incomplete NUMVAL emulation, `'  12A4'`) would turn
approved releases into false alarms — the 2026-11-28 history already shows one such rejected rule.

**M21 — "header inside item block consumed" (undoes the D2 correction).** Found at case 157, but
minimisation reached a 2-record input where COBOL stops early (D3, no full oracle), giving
APPROVED_DIVERGENCE via the partial-oracle path. On genuine D2 inputs M21 copies COBOL exactly
(FAITHFUL on those inputs). *Mechanism:* output alone cannot separate "regression that re-introduced
a legacy defect" from "release that legitimately keeps legacy behaviour" — the engine does not know
which corrections a release claims. Also, minimisation is allowed to move a case from a full-oracle
region into a no-oracle region, weakening the evidence.
*General fixes:* (a) **claims-based release** — each release ships a manifest of the corrections it
claims (D2 claimed ⇒ reproducing COBOL's D2 behaviour is a regression); (b) **oracle-class-preserving
minimisation** — a shrink step may not turn a full-oracle case into a NO_ORACLE case.

**Anti-overfitting protocol (K6, pre-registered before any run):**
1. Write the hypothesis and both rules in `docs/reviews/K6-protocol.md`; commit it (hash) **before**
   running anything.
2. Implement as a separate gate (`engine/contract_gate.py`) applied after `forensic_verdict`;
   `engine/verdict.py` stays protected; recorded verdicts are not rewritten.
3. Measure on seeds **2026 and 7** (both used before) **and a fresh seed never used (e.g. 31337)**, both
   pairs, all 43 cards, plus **5 new mutants per pair written and committed before the run**
   (families not in the catalogue).
4. Adoption gate: 0 false alarms on all approved and equivalent builds on all three seeds; report
   catches and misses as they are; if the gate fails, record "rejected" and keep current behaviour.
5. Never tune against M21/JM12 alone; report how many *new* mutants the rule catches.

## 5. Deterministic demo session (prepared and verified)

`scripts/demo_session.py` (new; imports `server.py` unchanged) deals the sealed deck from a fixed
seed (default 1202); discovery already uses seed 2026. Verified 2026-12-01 in **two fresh server
processes** each — identical verdicts, minimal records and money rows:

| Deck card (seed 1202) | Revealed | Verdict | Evidence |
|---|---|---|---|
| COBOL 15 | M8 | PORT DEFECT — grand total 999,999.99 vs 0.00 | `evidence/demo-rehearsal-cobol-python-20261201T061611Z.json` |
| COBOL 02 | FIX-PIC9_8V99_WRAP | APPROVED DIVERGENCE (correct) | same |
| COBOL 04 | M19 | HELD FOR REVIEW | same |
| COBOL 13 | M21 | APPROVED → **MISSED** (published) | same |
| JS 12 | JM4 | PORT DEFECT | `evidence/demo-rehearsal-js-python-20261201T061618Z.json` |
| JS 03 | JM12 | APPROVED → **MISSED** (published) | same |

Full sheet: `python scripts/demo_session.py --sheet`. Disclosure for the video: "deck order fixed for
this recording; the engine is never told what a card contains".

## 6. Three GUI concepts — recommendation

Static mockups in `docs/design/` (real numbers from evidence; Copilot marked K1 NOT BUILT):

| Concept | Screenshot | Strength | Weakness |
|---|---|---|---|
| **A · Command Center** | `docs/screenshots/design-concept-a-command-center.png`, `…-a-mobile-390.png` | everything judges score at once: decision, Court, code, timeline, impact, Copilot; maps 1:1 to K1/K3/K5/K7 | densest; needs K7c (largest UI task) |
| B · Courtroom | `docs/screenshots/design-concept-b-courtroom.png` | clearest story for the signature idea (correction vs regression, same input); best video frame | one case at a time; challenge and impact secondary |
| C · Telemetry Wall | `docs/screenshots/design-concept-c-telemetry.png` | strongest "at a glance" credibility (43-card matrix, benchmark) | REPLAY-heavy; weakest for live investigation; Copilot an afterthought |

**Recommendation: A** as the product layout, with **B's side-by-side "same input, two releases"
composition as the Court panel's comparison mode**, and C's verdict matrix as the challenge view.
If credits only allow K7a/K7b, the existing layout plus correct verdict colours is the fallback.

## 7. Minimum Kiro work and the two credit paths

Only calibration point: 2026-11-09, Kiro's agent used **50.19 credits for 16 turns** (~3.1 per turn,
`docs/KIRO_USAGE.md`). Estimates below are **turn ranges × that rate — rough, ±50 %**; K1's actual
use recalibrates everything after it.

| Task | Est. turns | Est. credits |
|---|---|---|
| K1 | 25–45 | 80–140 |
| K7a | 5–10 | 15–30 |
| K2 | 15–25 | 45–80 |
| K7b | 10–15 | 30–50 |
| K3 | 20–35 | 60–110 |
| K5 | 10–20 | 30–60 |
| K7c | 40–70 | 125–220 |
| K4 | 15–25 | 45–80 |
| K6 | 30–50 | 95–155 |
| K8 | 5–10 | 15–30 |

**Minimum meaningful, demonstrable enhancement:** K1 + K7a (≈ 95–170 credits): Kiro's own agent
answers a release question by running real verification tools on camera, and fixes a visible UI bug
with a failing-then-passing test. Add K2 (≈ 140–250 total) to show Kiro hooks guarding the oracle.

**Limited-credit path** (whatever is available before 2 Dec 18:00 IST): K1 → K7a → K2 → K7b. Stop at
any boundary; each step is independently demonstrable. Video uses the current UI + K1 transcript.

**Full-credit path** (4,000 credits): K1 → K7a → K2 → K7b → K3 → K5 → K7c → K4 → K6 → K8
(≈ 540–955 estimated, ample margin for review rework). Feature freeze 4 Dec 20:00 IST.

## 8. Exact first prompt for Kiro

Send **K1** from `docs/KIRO-EXECUTION-PROMPT.md` (common rules block + K1 block, updated 2026-12-01
to use the seeded deck 1202 and card 15). Pre-flight (owner, 2 minutes): Kiro Crew chat rooted at the
`revive` folder, provider = Kiro agent (not `claude_code`), credits visible, `git status` clean.
