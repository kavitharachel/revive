# Grand Prize readiness — critical audit and execution plan (2026-12-01)

Written by **Claude Code** (planning only; no product code changed). Supersedes the planning parts of
`WINNER-READINESS-2026-11-29.md` (whose measurements remain valid). No winning probability is
estimated. Companion files:

| File | Content |
|---|---|
| `docs/COMPETITIVE-MATRIX-2026-12-01.md` | Phase 2 — evidence-backed competitor matrix |
| `.kiro/specs/migration-court/` | Phases 3, 5, 6 — EARS requirements, architecture, UI spec, tasks (two paths) |
| `docs/DEMO-STORYBOARD-172S.md` | Phase 7 — 172-second storyboard |
| `docs/KIRO-EXECUTION-PROMPT.md` | Phase 6 — consolidated prompt for Kiro's native agent (**not executed**) |

---

## 0. The verdict first (be critical)

1. **Time is the binding constraint, not ideas.** Submissions close **4 Dec 2026, 2:00 pm PT
   (5 Dec, 03:30 IST)** — about **3 days** from now. Kiro credits are not yet delivered.
2. **Three submission basics are missing, and every strong competitor has them:** a public repo,
   a working URL, and a video. A feature that is not in the video and not reachable at the URL
   scores nothing. These come **before** any new feature.
3. **Genuine Kiro usage is the largest risk.** Recorded genuine Kiro-agent use is 16 turns /
   50.19 credits on 2026-11-09. Everything since was Claude Code, which the hackathon FAQ says does
   not count. Competitors show MCP servers, PreToolUse gates, powers, custom agents and Kiro-written
   specs. Stage 1 is pass/fail on "applies the required tools"; Technological Implementation (20 %)
   is explicitly "how well Kiro is used".
4. **"Real compiled COBOL as the oracle" is now table stakes.** At least six Resurrection entries
   verify against GnuCOBOL (section 2). REVIVE's defensible lead is narrower and must be the story:
   *telling an approved correction from a regression, proven by byte-exact counterfactual replay,
   measured on a sealed blind challenge across two language pairs with 0 false alarms and the misses
   published.*
5. **The new features are only worth building if they show up in 172 seconds and through Kiro.**
   The selected set (section 4) is chosen for that; the rest is explicitly deferred.

---

## 1. Phase 1 — actual baseline (verified 2026-12-01)

### 1.1 Repository state

| Item | Value |
|---|---|
| Path | `C:\Users\kavit\.kiro\crew\workspace\revive` |
| Branch / HEAD | `main` / `71040ab` (spec + hook plan); working tree clean before this planning commit |
| Rollback tags | `baseline-pre-universal-engine` (`cdd21fc`), `pre-kiro-agent-switch` |
| Backups | `~/.kiro/crew/backups/revive-20261128T080446`, `pre-kas-switch-20261129T075221` (+ daily memory DB copies to 2026-11-30) |
| Pushed / public | **No** — nothing pushed; repo private/local |
| Tests | 292 passed at `71040ab` (no code change since) |
| Size | `server.py` + `engine/*.py` + `ui/seance.html` ≈ 4,000 lines; 15 test files |

### 1.2 What is genuinely functional (run, with evidence)

| Capability | Status | Evidence |
|---|---|---|
| Shared forensic engine, 2 registered pairs (COBOL→Python 27 cards, JS→Python 16 cards) | **working** | `engine/`, `pairs/` |
| Black-box discovery (mined boundaries, field sweep, structural cases) with minimal counterexamples | **working** | benchmark files below |
| Counterfactual replay: byte-exact shadow port proves a divergence is a declared correction | **working** | `evidence/counterfactual-*` |
| Verdicts FAITHFUL / APPROVED_DIVERGENCE / PORT_DEFECT / UNRESOLVED; release banner BLOCK/APPROVE/HOLD/NO DIFFERENCE | **working** | UI, e2e |
| Blind sealed-card challenge, seed 2026: COBOL 17/19 caught, 6/6 approved, 0 false alarms; JS 9/11, 4/4, 0 | **measured** | `challenge-results-20261129T014856Z.json`, `…js-python-20261128T133102Z.json` |
| Held-out benchmark vs random at equal budget: JS 13/15 vs 6/15; COBOL 8/18 vs 3/18 | **measured** | `benchmark-discovery-*` |
| Forensic case files + bundles; Linux gate script (run on Windows) | **working** | `evidence/casefiles`, `scripts/linux_gate.py` |
| Hosted mode (allowlisted routes, heavy lock, rate limit, no uploaded code) | **tested locally only** | `tests/test_hosted.py` |
| e2e on real local server | 26/26 | `e2e-20261129T015817Z.json` |
| HTTP API | `/api/pairs, ports, compare, trace, casefile, counterexample(s), demo, evidence, pair/source, challenge/{cards,start,status,reveal}` | `server.py` |

### 1.3 Conceptual only (specified, not built)

Migration Copilot, Migration Court, autonomous repair, independent reverification, assurance
report, MCP server, Kiro hook execution, claims-based release, hosting, video. Nothing in the
spec folders `copilot-court-repair` / `migration-court` is implemented.

### 1.4 Missed defects, false alarms, held cases (unchanged, not hidden)

* Missed: **M21** (COBOL), **JM12** (JS) — the regression's visible effect equals a declared
  correction, so it is approved. A blunt fix produced 4 false alarms and was rejected.
* Held (UNRESOLVED): **M19**, **JM3** (mutation on the line the replay switch patches →
  shadow invalid); **M16** (equivalent change not provable).
* False alarms: **0** on both pairs, seed 2026; seed 7 COBOL run is pre-merge engine.

### 1.5 Technical debt, security weaknesses, demonstration risks

| # | Issue | Severity | Note |
|---|---|---|---|
| D1 | **No live URL**; Fly.io rejected by the zero-spend rule; Hugging Face free Docker Spaces have 2026 forum reports of being restricted to PRO (unverified) | **critical** | see §5 hosting decision |
| D2 | **No video** | **critical** | storyboard ready |
| D3 | **Repo not public** (required) | **critical** | owner approval |
| D4 | **Kiro usage thin**; hooks never fired inside Kiro; KAS loads only `.kiro/hooks/*.json` from the session root; default session root is the parent folder | **critical** | `docs/KIRO-HOOK-PLAN.md` |
| D5 | Linux execution never verified (no Docker/WSL locally) | high | GitHub Actions free runner could verify once the repo is public (owner approval) |
| D6 | Both legacy programs were written for this project (synthetic) — true of most competitors too | medium | say so |
| D7 | No EBCDIC / COMP-3 / copybook handling (MainframeGhost, Hollerith, edi820 have COMP-3 or copybooks) | medium | do not add now; state as limitation |
| D8 | Single-file UI (`ui/seance.html`) — a large redesign is high-risk in 3 days | medium | re-skin by tokens only |
| D9 | `hook_verify.py` runs the real compiler: as a PostFileSave hook it must stay time-boxed (300 s) and must never be triggered by protected files | low | matcher excludes them |
| D10 | Natural-language Copilot needs a model; zero spend means **no paid API** — the only free model is Kiro's own agent (credits) | design | §3 |
| D11 | Equivalent mutant M16 held: not a false alarm, but a judge may read UNRESOLVED as weakness | low | explain in video |

### 1.6 Kiro provenance (honest)

* Genuine Kiro-agent use: 2026-11-09, 16 turns, 50.19 credits (+0.27 memory agent).
* Claude Code inside Kiro Crew (2026-11-13 → 11-24): **does not count** per the FAQ.
* 2026-11-28 → 12-01 work (universal engine, JS pair, blind challenge, audits, all specs): Claude
  Code, outside Kiro; never to be attributed to Kiro.
* KAS 0.66.33 is now Kiro Crew's backend (`acp_backend = kas`); last test chat refused by the
  account's monthly limit. Credits: identity verified, delivery pending.

---

## 2. Phase 2 — competitive summary (full matrix in `COMPETITIVE-MATRIX-2026-12-01.md`)

Read 2026-12-01 from public READMEs and author posts; nothing was run or reproduced. Devpost pages
(rules, gallery) returned HTTP 403 to automated fetch today; rules are as read on 2026-11-29.

**Where REVIVE genuinely leads (on stated evidence; competitors may have unpublished features):**
1. Distinguishing *approved corrections* from *regressions* with a proof standard (byte-exact
   counterfactual replay). Closest: Rickygole/Necromancer records preserve-or-correct *decisions*
   "unconfirmed until a reviewer signs them" — decisions, not a replay proof.
2. A **sealed blind** regression-vs-correction challenge with false-alarm counting and published
   misses. Closest: Lazarus' 7-mutant sabotage panel (6/7 caught, 1 equivalent) and COBOL Coroner's
   six banking traps — neither includes approved corrections that must *not* be flagged.
3. **Targeted vs random at equal budget** on held-out seeds.
4. **Two language pairs** (COBOL, JavaScript) through one engine.

**Where REVIVE trails (verified on their pages):**
* Live URL: Lazarus, Coroner, Ghostwriter, Rickygole/Necromancer, Hollerith, edi820, NecroSpec.
* Video: Lazarus, edi820 (2 min 41 s).
* Kiro depth: MainframeGhost (PreToolUse gate exit 2, MCP server, custom agents, fail-closed),
  Coroner (power + MCP + skills + 16 specs + Stop hook re-prompt), edi820 (custom implementer +
  reviewer agents, Stop/PostTaskExec hooks, MCP), Hollerith (MCP + 3 hooks), VeriCOBOL (MCP + 3
  agents).
* Property-based testing with shrinking (Lazarus: fast-check; Rickygole, Coroner, MainframeGhost:
  Hypothesis).
* Mainframe formats (COMP-3/EBCDIC): MainframeGhost, Hollerith.
* Repair: VeriCOBOL feeds counterexamples back to an LLM (≤ 2 retries) — so "automatic repair" alone
  is **not** original. What would be: deterministic repair that must **preserve approved
  corrections** and pass an **independent** reverifier on **unseen seeds**.

**Defensible advantage to build:** *"Everyone checks the port against COBOL. REVIVE also knows when
COBOL was wrong — and keeps it fixed."* The Court + correction-preserving repair + independent
reverification + assurance report extend exactly that lead; the MCP/hook work closes the Kiro gap.

---

## 3. Phase 3 — Migration Court architecture (summary; detail in `.kiro/specs/migration-court/design.md`)

```
 Kiro agent (chat)  ──MCP──►  REVIVE MCP server (stdio, local)  ──►  engine (discover, replay, court,
   = conversational           read-only tools + 2 sandboxed           repair, reverify, report)
     Copilot                  jobs; every result has run_id                    │
        │                                                                      ▼
        │ edits port only ◄── PreToolUse guard hook (exit 2 on protected paths) evidence/*.json
        ▼
 PostFileSave hook ─► Independent Challenger (engine.discover, blind) ─► Court ─► release HOLD/BLOCK
                                                                     └─► Repair (temp dir) ─► Reverifier
                                                                          (python -I, seeds 41–43)
                                                                                 ▼
                                                          Assurance Report ─► human approval (local)
```

* **A. Copilot** = Kiro's own agent through the REVIVE MCP server (no paid API; Kiro credits only,
  development/demo time). Every factual sentence must cite a `run_id` / evidence file returned by a
  tool. Hosted/public page: **deterministic fallback** answering a fixed question set from evidence,
  labelled "Deterministic answer — no AI".
* **B. Migration Agent** = Kiro agent editing *only* port files; the PreToolUse guard (KAS: exit
  code 2 blocks `PreToolUse`, verified in the KAS 0.66.33 bundle) refuses writes to legacy code,
  goldens, ledgers, evidence and the verifier.
* **C. Independent Challenger** = existing blind `engine.discover` (mined boundaries + sweep +
  minimisation), invoked by hook/tool; it never receives the agent's text or confidence.
* **D. Repair + reverification** = `copilot-court-repair` R3/R4 plus: approved-correction cards must
  still be approved (correction preservation), ≤ 3 attempts per ruling, failed repair = temp dir
  discarded (rollback is structural), release requires a recorded human approval.
* **E. Assurance Report** = `revive.assurance/1` JSON + printable HTML: hashes, contracts (ledger),
  results, counterexamples, approved corrections, unresolved risks, reproduce commands, limitations
  ("finite testing; not a proof of correctness").

---

## 4. Phase 4 — innovations, evaluated (1 = low … 5 = high)

| # | Innovation | Orig. | Biz value | Depth | Agentic | Kiro | Feasible by 4 Dec | Demo | Competitive evidence | Decision |
|---|---|---|---|---|---|---|---|---|---|---|
| I1 | **REVIVE MCP server — Kiro agent becomes the evidence-grounded Copilot** (tools return run ids; answers must cite) | 3 | 4 | 3 | 5 | 5 | 4 | 5 | Coroner/MainframeGhost/Hollerith/VeriCOBOL have MCP for *running* checks; none stated for adjudication/citations | **Path A** |
| I2 | **Correction-preserving repair**: a repair is rejected if any approved correction stops being approved | 5 | 5 | 4 | 4 | 3 | 3 | 5 | no competitor states it; VeriCOBOL repair has no corrections concept | **Path A** (narrow) |
| I3 | **Independent reverifier on unseen seeds, sealed result hash** | 4 | 5 | 4 | 4 | 2 | 3 | 5 | VeriCOBOL re-checks with same harness; independence not stated | **Path A** |
| I4 | **Migration Court record** (prosecution/defence/admissibility/bench, verdict-identical) | 4 | 4 | 3 | 3 | 2 | 5 | 5 | none stated | **Path A** |
| I5 | **Migration Assurance Report** (hashes, contracts, results, limits, reproduce commands) | 3 | 5 | 3 | 2 | 2 | 5 | 4 | edi820 has verdict + register; Coroner `failure_report.json`; no signed multi-section report stated | **Path A** |
| I6 | **Protected-scope PreToolUse guard** (Kiro agent physically cannot edit the oracle/goldens/ledger) | 2 | 4 | 2 | 3 | 5 | 5 | 4 | MainframeGhost already has one → not original; still required for B | **Path A** (cheap, needed) |
| I7 | **Claims-based release** (port declares which corrections it claims; unclaimed correction-shaped effect = regression) — targets M21/JM12 | 5 | 4 | 4 | 2 | 2 | 2 | 3 | none stated | Path B, only behind 0-false-alarm gate |
| I8 | **Browser-live JS pair** (legacy JS runs natively, Python port in Pyodide) → free live URL with *real* execution | 3 | 3 | 4 | 1 | 2 | 2 | 4 | edi820/Hollerith run in-browser (no port execution) | Path B; replay-only static page in Path A |
| I9 | **Kiro-vs-Challenger loop**: Kiro edits port → PostFileSave hook runs the Challenger → Court ruling returned; Kiro cannot mark its own work done | 3 | 4 | 3 | 5 | 5 | 3 | 5 | Coroner Stop-hook re-prompt, MainframeGhost veto → partly done by others | **Path A** as the demo's agent beat (uses I1+I6) |
| I10 | **Business-impact view**: money deltas per counterexample population ("cents misposted in N sampled invoices") | 2 | 5 | 2 | 1 | 1 | 4 | 4 | MainframeGhost reports $ misposted | Path B (must be labelled sample-based) |
| I11 | **Appeal** (separate process, new seed, both rulings kept) | 3 | 3 | 2 | 2 | 1 | 4 | 2 | none stated | Path B |
| I12 | **Spec→test→evidence traceability matrix** generated from EARS ids | 2 | 3 | 2 | 1 | 4 | 4 | 2 | edi820 has `check:claims` | Path B |
| I13 | **Prompt-injection red-team suite** for the Copilot (instructions hidden in input records / evidence text) | 3 | 4 | 3 | 3 | 3 | 4 | 3 | edi820 limits live calls; injection tests not stated | **Path A** (tests only) |

Rejected outright: a generic chat window over a paid LLM (cost + "chatbot wrapper"); more agents
for their own sake (custom-agent count is not a criterion); EBCDIC/COMP-3 support (cannot be done
credibly in 3 days); claiming arbitrary languages.

**Selected (Path A):** I1, I4, I5, I6, I9, I13, and I2+I3 *narrowly* (repair catalogue limited to
operator / constant / rounding edits, evaluated on **every** regression card with results
published, whatever they are).

---

## 5. Prioritised execution plan

Times are IST. Hard freeze: **4 Dec 20:00 IST** (feature work stops; only video, URL, docs).

### P0 — no-regret, independent of credits (owner + Claude, no feature code)

| # | Action | Who | Cost |
|---|---|---|---|
| P0.1 | Restart gateway; confirm credits; Phase 0 Kiro checks (`KIRO-HOOK-PLAN.md`) | owner, then Kiro, Claude verifies | 0 |
| P0.2 | Decide hosting (zero-spend): **(a)** GitHub Pages static REPLAY page from recorded evidence (needs public repo) — honest "REPLAY" label, no live execution; **(b)** Hugging Face Docker Space *if* the free tier is actually offered to the account (2026 reports say it may not be); **(c)** local-only + video, with run instructions (risk: rules ask for a URL). Recommendation: **(a) now, (b) attempted in parallel**, never a card on file | owner approval | 0 |
| P0.3 | Make the repo public (licence visible) — after Claude's secret/path scan | owner approval | 0 |
| P0.4 | Record a **fallback video** today from the current, working product (blind challenge + replay + two pairs). Replace later only if Path A lands | owner | 0 |

### Path A — minimal high-impact (fits limited credits; target done by 3 Dec 23:59 IST)

Ordered by competitive impact ÷ risk. Each task: Kiro implements, Claude reviews (`docs/reviews/`).

1. **A0** Kiro Phase 0: session rooted at `revive`; Kiro creates `revive-verify.json` (PostFileSave)
   and `revive-guard.json` (PreToolUse, exit 2) hooks; both proven to fire. *(I6, Kiro evidence)*
2. **A1** `engine/court.py` verdict-preserving court records + release ruling. *(I4)*
3. **A2** `revive_mcp/server.py` stdio MCP server (stdlib only), read-only tools + `run_card`; `.kiro/settings/mcp.json`. *(I1)*
4. **A3** `engine/assurance.py` report JSON + HTML. *(I5)*
5. **A4** Copilot steering + prompt-injection tests + deterministic fallback endpoint. *(I13, I1)*
6. **A5** Repair (SBFL + small catalogue) + Reverifier (`python -I`, seeds 41–43, correction
   preservation) + `scripts/repair_all.py` on all regression cards. *(I2, I3)* — **cut first** if
   behind schedule; the demo then shows Court + Copilot + Assurance only.
7. **A6** UI: Court panel, Repair panel, Assurance download, new tokens (re-skin only).
8. **A7** Static REPLAY page build for GitHub Pages.

### Path B — full (if 4,000 credits arrive early and A finishes by 3 Dec noon IST)

B1 appeal (I11); B2 claims-based release experiment with 0-false-alarm gate (I7); B3 Copilot
dossier + ledger proposals (copilot-court-repair R1); B4 business-impact view (I10); B5
Pyodide live JS pair (I8); B6 Hypothesis property tests (needs owner approval for the dev
dependency); B7 traceability matrix (I12); B8 Linux verification via a free GitHub Actions runner
(public repo; owner approval).

### Kill criteria (decided now so they are not argued later)

* Credits not usable by **2 Dec 18:00 IST** → no new features; submit the current product with
  P0 items and the honest Kiro record.
* Any task whose review is CHANGES REQUESTED twice → dropped.
* Any change that alters a recorded verdict or raises a false alarm → reverted (tag
  `pre-kiro-agent-switch`).

---

## 6. Constraints honoured in this planning step

No product code changed; nothing pushed, published, deployed or paid; no competitor numbers
invented (all quoted from their own pages, marked unverified); no Claude work labelled as Kiro work.
