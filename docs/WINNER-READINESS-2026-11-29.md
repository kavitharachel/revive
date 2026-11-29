# Final readiness audit — 2026-11-29 (evidence-backed; no win probability is estimated)

Supersedes `WINNER-READINESS-2026-11-28.md`. Every result names its evidence file.

## 1. Official rules (read 2026-11-29 at kiroween.devpost.com/rules, "Updated November 16, 2026")

| Rule | What it says | REVIVE status |
|---|---|---|
| Deadline | Submissions close **4 Dec 2026, 2:00 pm Pacific** ("No extensions") | open |
| Kiro credits | request by 1 Dec 2026 12:00 pm PT | owner |
| **Eligibility** | not open to residents of a list of countries that **includes the United Arab Emirates** (also Quebec, Argentina, Brazil, Italy, Philippines, Russia, sanctioned countries); age of majority; teams ≤ 3 | owner confirmed residence in **Bangalore, India** (2026-11-29); India is not on the excluded list |
| New projects only | built after 30 Oct 2026; disclose pre-existing code | first Kiro Crew chat 2026-11-09, first commit 2026-11-15 |
| Must use Kiro | "using Kiro (IDE, CLI, Web, and/or Kiro Crew)"; "Insufficient use of Kiro will result in disqualification" | **weakest point** (section 5) |
| Working app URL | "Provide a URL to your functional application(s)" | not hosted yet (section 6) |
| Video | under 3 minutes, public on YouTube | not recorded |
| Repository | public GitHub, open-source licence visible in About, all code and instructions | `LICENSE` present; repo not public |
| `/.kiro` at repo root, not git-ignored | specs, hooks, steering | present; `.gitignore` re-includes it |
| Kiro write-up | how Kiro was used (IDE/CLI/Crew, agents, hooks, specs, steering, MCP, PBT, powers) | `docs/KIRO_USAGE.md` (honest, thin) |
| Categories | Resurrection, Frankenstein, Skeleton Crew, Costume Contest | Resurrection |
| Prizes | overall $30k / $20k / $10k; $5k per category; bonuses (startup $10k, Best Demo $1k, Kiro Crew app $1k, blog, social, student) | — |
| Judging | Stage 1 pass/fail (fits theme, applies required tools); Stage 2 five criteria at 20 % each: **Potential Impact, Technological Implementation (how well Kiro is used), Design, Innovation, Presentation** | — |

The 2026 criteria are the ones above; nothing from 2025 is assumed.

## 2. Measured results, both migration pairs (code as merged)

| | COBOL → Python (27 cards) | JavaScript → Python (16 cards) |
|---|---|---|
| Results file (seed 2026) | `evidence/challenge-results-20261129T014856Z.json` (final engine) | `evidence/challenge-results-js-python-20261128T133102Z.json` |
| Same code as now (fingerprint) | yes | yes |
| Regressions caught | 17 of 19 | 9 of 11 |
| Missed | M21 | JM12 |
| Held for review (UNRESOLVED) | M19 | JM3 |
| Equivalent change | M18 correct; M16 held (UNRESOLVED) | JM10 correct |
| Approved releases recognised | 6 of 6 | 4 of 4 |
| False alarms | 0 | 0 |
| Held-out seed 7 | 0 missed (M16, M19, M21 held) — `…20261128T124923Z.json`, pre-merge engine | 9/11, JM12 missed, JM3 held — `…js-python-20261128T133916Z.json`, same code as now |

The COBOL final-engine run is identical to the extraction parity run (`…20261128T130924Z.json`) on
every recorded field except timings.

## 3. Held-out benchmark — targeted vs random, same budget, seeds 11–13

Only regressions that pass every golden test; budget = the targeted schedule's own length;
seeds never used for any change.

| Pair | Targeted | Random | File |
|---|---|---|---|
| JavaScript → Python | **13 / 15** | 6 / 15 | `evidence/benchmark-discovery-js-python-20261128T134436Z.json` |
| COBOL → Python | **8 / 18** | 3 / 18 | `evidence/benchmark-discovery-cobol-python-20261129T015440Z.json` |

Targeted wins come from mined boundaries, the field sweep and structural cases (JM1, JM7, M12,
M20). Where both find a defect, random is as fast or faster (COBOL M8; JS median 32.5 vs 56
cases). "Found" is discovery's stop rule; for COBOL M7/M19 the difference appears only on inputs
that also trigger a declared correction, which the full pipeline resolves by replay (M7 caught,
M19 held) and the benchmark does not count.

## 4. Remaining missed and unresolved cases (not hidden)

* **M21 / JM12 — missed:** a regression whose visible effect equals a declared correction is
  approved. Needs a per-release "claims" statement; a blunt rule was tried and caused 4 false
  alarms (rejected, recorded in `docs/BLIND-CHALLENGE.md`).
* **M19 / JM3 — held:** the mutation edits the line the counterfactual switch patches, so replay
  cannot run (SHADOW_INVALID). Held for a person; never counted as caught.
* **M16 — held:** an equivalent change that the engine could not prove equivalent.

## 5. Kiro usage (genuine only)

Installation check, 2026-11-29 (read-only; nothing installed, reinstalled or signed in):

| Item | Finding |
|---|---|
| Kiro Crew | **installed and running**, version 0.12.2; gateway on `127.0.0.1:5476`; bundles the Kiro Agent Service (KAS 0.66.33, `@kiro/agent`) |
| Kiro IDE / Kiro CLI | no separate install found (no install folder, not on PATH, not in Windows' installed-programs list) |
| Default agent provider | `acp` with `acp_backend = claude`; model `auto`; workspaces `default` and `member-mate` |
| Dashboard sign-in | **expired**: the dashboard shows "Session expired. Run kirocrew token in a terminal, then paste the sign-in URL" |
| Kiro account sign-in / credits balance | **not visible locally**; the balance lives in the Kiro account. Kiro Crew's own usage log is below |

Kiro Crew usage log (`~/.kiro/crew/usage/tokens`, credits as recorded by Kiro Crew):

| Chat | Provider / model | Turns | Credits | Dates |
|---|---|---|---|---|
| "REVIVE: The Séance Engine." | `acp` / `auto` (Kiro agent) | 16 | **50.19** | 2026-11-09 |
| same chat | `claude_code` | 12 | 0 | 2026-11-13 – 11-24 |
| second chat (created 2026-11-17) | `claude_code` | 23 | 0 | 2026-11-17 – 11-21 |
| memory agent | `acp` | 1 | 0.27 | 2026-11-09 |

**Hackathon FAQ (kiroween.devpost.com/details/credit-info, read 2026-11-29):** "Can I use another
agent (such as Claude Code) inside Kiro Crew? Please build with Kiro's own agent. Work done through
another harness doesn't count as using Kiro for this hackathon." So the `claude_code` rows above
do **not** count.

Kiro Crew agent check, 2026-11-29 (`kirocrew doctor`, `kirocrew kas whoami/status/route`):
Kiro identity signed in through Kiro Crew's vault (Google, refresh token present); but the
configured backend is `acp_backend = claude`, kiro-cli is not installed (the sign-in route points
to it), and Kiro Crew's own engine (KAS 0.66.33) is not installed (`agent.kas_bundle = false`).
**Kiro's own agent cannot run here until one of those is set up** (owner approval needed).

So: **genuine Kiro-model use is recorded on 2026-11-09** (16 turns, 50.19 credits, the chat that
planned and built Phase 1). From 11-13 on, the Kiro Crew chats ran Claude Code (0 Kiro credits).
The 2026-11-28/29 work (universal engine, JS pair, Blind Challenge, this audit) was Claude Code run
directly, outside Kiro Crew, and is not claimed as Kiro usage.

* `.kiro/specs` (6), `.kiro/steering` (3), `.kiro/hooks` (1 active) exist in Kiro's format, written
  by agents; none came from Kiro IDE spec mode; the hook has never fired inside Kiro.

Under the 2026 rules this remains the **main disqualification risk** (Stage 1 "reasonably applies
the required tools") and costs points in Technological Implementation (20 %). Owner steps: renew
the Kiro Crew sign-in (`kirocrew token`, then paste the URL into the dashboard banner), check the
credit balance in the Kiro account, request hackathon credits before 1 Dec 12:00 pm PT, and run the
remaining work through Kiro Crew with the Kiro agent provider so it is recorded.

## 6. Linux, hosting, fresh clone, browser

| Check | Result |
|---|---|
| Regression suite | 292 passed (`python -m pytest -q`, 2026-11-29) |
| End-to-end on the real server | 26/26 (`evidence/e2e-20261129T015817Z.json`) |
| Build gate, run on Windows | PASSED: 4 COBOL goldens, 12/12 case-file bundles, M8 and FIX-PIC9_8V99_WRAP smoke, 3 JS goldens re-captured by real Node v24.18.0, JM1 and FIX-FLOAT_MONEY smoke |
| **Linux execution** | **not verified.** No Docker, WSL not installed. The image (Debian trixie, gnucobol3 3.2, nodejs) is prepared; its build runs the same gate |
| Hosting | not deployed. Fly.io, one 1 GB machine: US$6.70 or 8.78/month list (Fly pages disagree), ≈ $6.80–8.90 with egress; volumes and IPv4 not needed. Needs owner account, card and approval |
| Browser (Chrome, local server) | both pairs load with recorded results (COBOL 17/19, JS 9/11); live cards played: JS card 03 RELEASE APPROVED, COBOL card 05 RELEASE APPROVED, card 01 HOLD FOR REVIEW, card 02 RELEASE BLOCKED; no console errors |
| Fresh clone | passed (section 8) |

## 7. Competitive position (against COBOL Coroner as inspected 2026-11-22; not re-checked)

Advantages REVIVE can show with evidence: the legacy program can be wrong and REVIVE proves which
differences are declared corrections (counterfactual replay); a blind regression-vs-correction
challenge on two language pairs with 0 false alarms; defects golden tests miss are caught
(COBOL M7, M8, M12, M20; JS JM1, JM7, JM8); targeted search beats random at equal budget on both
pairs (JS 13/15 vs 6/15; COBOL 8/18 vs 3/18).

Weaknesses: Kiro evidence; no live URL yet; both legacy programs were written for this project;
no mainframe data formats (EBCDIC, COMP-3); two pairs only, both with Python targets.

## 8. Fresh clone of merged `main`

`git clone` of local `main` at merge commit `2c41bb1` into an empty folder (2026-11-29):
292 tests passed; `scripts/linux_gate.py` GATE PASSED (both pairs, run on Windows); hook check 6/6
PASS; both pairs' recorded results resolve to the same files (fingerprints match in the clone:
COBOL 17/19, JS 9/11). The clone was deleted afterwards. Rollback point: tag
`baseline-pre-universal-engine` (`cdd21fc`).

## 9. Open items before submission (owner decisions marked)

| # | Item | Who |
|---|---|---|
| 1 | Renew Kiro Crew sign-in; check credit balance; request hackathon credits (by 1 Dec, 12:00 pm PT) | owner |
| 2 | Do remaining work through Kiro Crew's Kiro agent provider; make the hook fire inside Kiro | owner + agent |
| 3 | Approve Fly.io (account, card) for the required app URL; then Linux build + deploy | owner approval |
| 4 | Make the GitHub repo public (licence visible in About) | owner approval |
| 5 | Record the < 3 min video and upload publicly to YouTube | owner |
| 6 | Fill the Devpost form (Resurrection), Kiro write-up, submit before 4 Dec, 2:00 pm PT | owner |

Nothing has been deployed, published, pushed or paid for.
