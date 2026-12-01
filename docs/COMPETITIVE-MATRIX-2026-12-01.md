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
