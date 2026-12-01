# Competitive matrix — Kiroween 2026, Resurrection-relevant entries (read 2026-12-01)

Method: public READMEs and author posts, read by Claude Code on 2026-12-01. **Nothing was run or
reproduced.** "—" means *not stated on the page read*, which is **not** evidence the feature is
absent. Numbers are the projects' own claims. Devpost rules/gallery pages returned HTTP 403 to
automated fetch on 2026-12-01; the gallery was therefore not surveyed and stronger entries may
exist. Requested names not found: "NecroSpec AI" (closest: NecroSpec Studio), "NecroBOL" (no
result), "Lazarus" (found: gtogbes/lazarus).

## Sources

| Short name | Source |
|---|---|
| REVIVE | this repository, own measured evidence |
| Lazarus | https://dev.to/gtogbes/lazarus-proving-a-cobol-port-is-right-one-penny-at-a-time-5cf (repo github.com/gtogbes/lazarus, not read) |
| Necromancer-R | https://dev.to/ricky_gole_5f9c8df8a470d2/i-let-kiro-translate-a-cobol-paragraph-the-compiled-cobol-said-it-was-wrong-2393-times-2m5n |
| Necromancer-A | https://github.com/AishaSimrah/necromancer-cobol |
| COBOL Coroner | https://github.com/yarahmouni/cobol-coroner (end of README read as a summary) |
| MainframeGhost | https://github.com/Divyanshu-kumar14/mainframe-ghost |
| VeriCOBOL | https://github.com/imuhammadahmaddev/vericobol |
| Ghostwriter | https://github.com/kulkarniyogesh/ghostwriter |
| edi820 | https://github.com/luke-shin-ai/edi820-workbench |
| Hollerith | https://glama.ai/mcp/servers/JINGJAYHUANG/kirospec-resurrection |
| NecroSpec Studio | https://github.com/hariomkushwaha-tx/NecroSpec-Studio (Frankenstein + Costume Contest) |

## Verification capability

| | Source → target | Real legacy oracle | Method | Shrinks counterexample | Approved corrections vs regressions | Auto repair | Measured detection |
|---|---|---|---|---|---|---|---|
| **REVIVE** | COBOL→Py, JS→Py | GnuCOBOL binary; Node.js | targeted discovery + replay | yes | **yes — byte-exact counterfactual replay; ledger** | specified only | blind 43 cards: 17/19 + 9/11 caught, 10/10 approvals, 0 false alarms; misses published |
| Lazarus | COBOL→TS | GnuCOBOL 3.1.2 (on AWS Lambda) | fast-check PBT, 2,000 cases | yes (fast-check) | — | — | 6/7 sabotage mutants (7th equivalent) |
| Necromancer-R | COBOL→Py | GnuCOBOL 3.1.2 | differential + Hypothesis | yes | decision records "unconfirmed until a reviewer signs" | — (human decides) | 2,393/51,251 → 0 over 3 versions |
| Necromancer-A | COBOL→TS | GnuCOBOL | PBT | — | — | — | — ("starter kit") |
| COBOL Coroner | COBOL→Java | GnuCOBOL 3.2 | differential, no tolerance; Hypothesis + jqwik | minimal case in report | — | — (Stop hook re-prompts agent ≤ 3) | 6 traps × 2,000 cases, all faulty detected; "not real-world statistics" |
| MainframeGhost | COBOL→Py | GnuCOBOL 3.1.2, Docker, no network | 10,000-record corpus, goldens with SHA-256, Hypothesis | — | — ("modified fixture counts as drift") | agent fixes from veto output | 3 faulty variants 4,937–5,383/10,000 differ; hardened 0 |
| VeriCOBOL | COBOL→Py | GnuCOBOL `cobc` | randomised adversarial, 150 cases | — (first counterexample) | — (exact 0 difference required) | **yes, LLM, ≤ 2 retries** | — |
| Ghostwriter | many→Py | — | generated unit tests | — | — | — | — |
| edi820 | copybook data (no translation) | bank-published BAI2 files | 334 tests, 31 properties, claims check | — | human waive/release register; "never turns a verdict green" | — | — |
| Hollerith | punch cards / COMP-3 tape → ledger | synthetic fixtures | 9 correctness properties | — | — | — | exact $ variance |
| NecroSpec Studio | node graph → web code | none (lint + build) | — | — | — | — | — |

## Kiro usage and submission readiness (as stated)

| | Specs | Hooks (triggers) | Steering | MCP | Agents / powers / skills | Live URL | Video | Runtime LLM |
|---|---|---|---|---|---|---|---|---|
| **REVIVE** | 6 + 2 drafted (agent-written) | 1 IDE-format, **never fired in Kiro** | 3 | **none** | none | **none** | **none** | none |
| Lazarus | 3 | PostFileSave (+2 others) | 1 | Context7, Playwright, AWS IaC | — | yes | yes | — |
| Necromancer-R | yes (Kiro-written) | agent hooks on save | did not load (author says) | oracle MCP | custom agents | yes | — | — |
| Coroner | 16 | preToolUse git gate, Stop, save | 7 | via power | power, 3 skills, auditor agent | yes | — (GIF) | none for verdict |
| MainframeGhost | 1 (EARS) | **PreToolUse exit 2, fail-closed** | 1 | yes (3 tools) | porter + auditor agents, skills | — (local) | — | optional Bedrock |
| VeriCOBOL | 4 | 2 (types —) | yes | GnuCOBOL MCP | 3 agents; Kiro Crew named | — | — | **required** (API key) |
| edi820 | 1 (33 EARS) | save, Stop, PostTaskExec | 5 | 5 tools | implementer + reviewer agents; Kiro CLI | yes (static) | yes 2:41 | optional, default off |
| Hollerith | 1 | 3 × fileEdited | 3 | 4 tools | — | yes (Pages) | — | — |

## Reading of the matrix

* **REVIVE leads** on the approved-correction problem (with a proof standard), sealed blind
  measurement including false alarms, equal-budget benchmark, and two language pairs.
* **REVIVE trails** on every submission-readiness column (URL, video, public repo) and on visible
  Kiro integration (MCP, PreToolUse gate, agents, hooks that demonstrably fire). Those gaps are
  cheaper to close than the leads are to copy — so closing them is the priority.
* **Not original any more:** real-oracle verification; PBT with shrinking; PreToolUse guard;
  LLM repair loops; Stop-hook re-prompting; MCP oracle tools. REVIVE should use the hooks/MCP for
  credibility, but must not present them as its innovation.
* **Still unclaimed by anyone (on the pages read):** correction-preserving repair, independent
  reverification on unseen seeds, adjudication with an explicit admissibility rule, and an
  assurance report that states its own limitations and misses.

## The five strongest threats (assessed 2026-12-01)

Selection criterion: closest to REVIVE's claim (verifying a migration against a real legacy
runtime) **and** strongest visible submission (live URL, video, Kiro depth). Ordered by threat.
"Verified" means stated on the page read, not reproduced by us. No scores are estimated.

### 1. Lazarus (gtogbes)
* **Verified:** COBOL→TypeScript; GnuCOBOL 3.1.2 on AWS Lambda; outputs compared byte for byte;
  fast-check 2,000 cases per proof with shrinking (example: 19 shrink steps); sabotage panel of 7
  porting mistakes, 6 caught, 1 equivalent; live app and YouTube video; 3 specs, PostFileSave hook,
  steering, 3 MCP servers.
* **Stronger than REVIVE:** live hosted execution with streaming progress; a video; a polished
  "prove it" interaction; shrinking shown visually; explicit Kiro hook story.
* **REVIVE leads:** approved corrections proven by replay (Lazarus states plain pass/fail); a
  sealed blind challenge that includes releases which must *not* be flagged (false alarms counted,
  0); two language pairs; equal-budget benchmark against random.
* **Unknowns:** repository contents, test counts, whether intentional differences can be declared,
  cost/limits of the live backend.
* **Highest-impact response:** put the correction-vs-regression moment (same input, two ports,
  replay table) in the first 60 seconds of the video and on the public page — the one thing
  Lazarus's pass/fail cannot express.

### 2. COBOL Coroner (yarahmouni)
* **Verified:** audits COBOL→Java ports against GnuCOBOL 3.2, field-by-field with no tolerance;
  Hypothesis + jqwik properties; six banking traps × 2,000 cases; independence test across agents;
  coverage figures; live demo + static copy; 16 specs, preToolUse git gate, Stop hook re-prompting
  the agent, a Kiro **power** with MCP, 3 skills, a custom auditor agent; 198 commits.
* **Stronger:** depth and visibility of Kiro integration (power, skills, hooks that act on the
  agent); live demo; breadth of documentation.
* **REVIVE leads:** treats the legacy program as fallible with a proof standard (Coroner: COBOL is
  the truth); blind measurement with false-alarm counting; second language pair.
* **Unknowns:** whether its traps include intentional corrections; README's end was read as a
  summary only.
* **Highest-impact response:** genuine Kiro work through Kiro's own agent — MCP server + guard hook
  + Kiro-implemented Court (Path A0–A2) — otherwise REVIVE loses Technological Implementation to
  Coroner outright.

### 3. MainframeGhost (Divyanshu-kumar14)
* **Verified:** COBOL→Python; GnuCOBOL 3.1.2 in Docker, no network; goldens with SHA-256; 10,000
  seeded accounts with $-misposted figures per faulty port; Hypothesis; **PreToolUse hook that blocks
  with exit 2, fail-closed**; MCP server (incl. COMP-3 decoding); porter + read-only auditor agents;
  IBM 3278 terminal UI; 100 tests; optional Bedrock.
* **Stronger:** the agent guard is real and demonstrable; COMP-3; business-impact framing in $.
* **REVIVE leads:** discrimination between approved correction and regression (MainframeGhost: any
  modified fixture is drift); blind challenge; minimal counterexamples; two pairs.
* **Unknowns:** no live URL or video stated; how its numbers were produced.
* **Highest-impact response:** REVIVE's guard hook must exist *and fire inside Kiro on camera*;
  present it as hygiene, not innovation, since MainframeGhost did it first.

### 4. Necromancer (Rickygole, COBOL→Python)
* **Verified:** GnuCOBOL 3.1.2 oracle; 51,251 cases; 2,393 → 3 → 0 mismatches across versions,
  with "evidence over those cases, not a proof"; shrinking; **decision records to preserve legacy
  quirks, "unconfirmed until a reviewer signs them"**; Hypothesis; oracle MCP server; custom agents;
  Kiro-written specs; live site.
* **Stronger:** an honest, compelling narrative written by the author; a live site; the human
  sign-off concept is close to REVIVE's ledger.
* **REVIVE leads:** a decision becomes *approved* only when replay reproduces the legacy output
  byte for byte, not by signature alone; blind measurement; regression/correction separation per
  case.
* **Unknowns:** repository details; whether decisions are checked against outputs.
* **Highest-impact response:** in the write-up, make the distinction explicit: "a signature
  records intent; replay proves the difference is only that intent".

### 5. edi820-workbench (luke-shin-ai)
* **Verified:** reconciliation of fixed-width EDI files via COBOL copybooks against bank-published
  BAI2 files; 334 tests incl. 31 properties; 33 EARS requirements; claims checker; human
  waive/release register that "never turns a verdict green"; implementer + reviewer custom agents;
  hooks on save, Stop and PostTaskExec; MCP with scoped tools; static live demo; 2 min 41 s video;
  honest "Kiro Crew not used" statement.
* **Stronger:** submission discipline (video, static demo, claims check, scoped MCP), a
  reviewer-agent workflow very similar to the one REVIVE planned, real-world published data files.
* **REVIVE leads:** executes and verifies a migrated program (edi820 does not translate or execute
  code); counterfactual replay; blind challenge.
* **Unknowns:** none material to the comparison; different problem.
* **Highest-impact response:** match its submission discipline — public static demo, video, a
  claims check (`tests/test_site.py` already recomputes the headline numbers from evidence).

### Not in the top five
VeriCOBOL (LLM repair loop, but needs a paid API key, no live URL stated), Necromancer-A (self-
described starter kit), Ghostwriter (no verification against a runtime stated), Hollerith
(different problem, synthetic data), NecroSpec Studio (different category).
