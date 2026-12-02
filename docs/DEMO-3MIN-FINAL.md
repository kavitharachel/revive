# Three-minute demonstration (deterministic, only features that were run in a real browser)

Every step below was exercised by `scripts/browser_check.py` (33 of 33 checks, `evidence/browser-check-20261202T132312Z.json`).
The timings are targets for a spoken demo; the only step with variable length is the live card.

## Setup (once, before recording)
```
cd revive
python scripts\demo_session.py            # deck order fixed by seed 1202; serves http://127.0.0.1:7878/
```
Say in the video: "the deck order is fixed for this recording; the engine is still told nothing about the card".
Open: `http://127.0.0.1:7878/#command-center?run=case-mut-M8-s2026-M8-49aadef61c87&tab=money`
Window 1440 x 900. Close other tabs (the machine has about 8 GB).

## Script
| Time | Show | Say (plain words) | What must be on screen |
|---|---|---|---|
| 0:00-0:15 | Page header | "A migrated program passes its tests and still loses money. REVIVE checks it against the real old program." | Title, LIVE LOCAL EXECUTION strip |
| 0:15-0:45 | Decision banner, court docket | "This port passes every golden test. REVIVE blocks the release. The grand total is 1,156,068.82 short, read from the two real reports. The engine never approves a release; a person does." | `RELEASE BLOCKED`, `-1156068.82`, `A person decides`, docket with Prosecution / Defence / Bench, `7 of 7` replay attempts failed |
| 0:45-1:15 | Copilot panel | Click "Why was this release blocked?", then "What is the business impact of this case?". Type `sing me a song`. "No AI model. Five fixed questions, answered from the evidence file, with the run id. Anything else is refused." | `NO AI` tag, run id, money table; the refusal line |
| 1:15-1:55 | Release check (scroll one screen), click CARD 01 | "Now a live run: the real COBOL program against a sealed port. Nothing about the card is shown until the run ends." | After the run a `LIVE` item appears first in the candidate list; banner `RELEASE BLOCKED`, money `-0.01` (legacy 100.02, port 100.01) |
| 1:55-2:25 | Tabs Assurance, then Repair | Assurance: "One printable report per run, no absolute paths, with a hash." Click Open printable report. Repair: "The engine proposed repairs for 12 regressions. An independent audit checked them on a new seed: nine are the shipped code, two differ in text only, and one behaves differently from the shipped code and still passed. Passing is not proof." | Report page; Repair tab: `Independent audit`, the red `BEHAVES DIFFERENTLY` badge on JavaScript card 7 |
| 2:25-2:50 | Terminal or README section "Refusal-obligation experiment" | "We tried a rule that would catch two more bugs. On 15 new mutants it caught nothing extra, and earlier it flagged four correct releases. So it stays off. We publish the negative result." | `decision: KEEP_DISABLED` in `evidence/k6-holdout-summary-*.json` |
| 2:50-3:00 | Banner again | "REVIVE shows what is proven, what is held, and who decides." | |

## Fallbacks
* If the live card is slow, skip to 1:55 and say it was recorded earlier: `docs/screenshots/final-desktop-live-result.png`.
* Everything except the live card is REPLAY and works with no COBOL installed: `https://kavitharachel.github.io/revive/` (static site, built by `scripts/build_site.py`; not rebuilt in this gate).

## Do not say
* "Verified in the Kiro IDE" for the guard hook or the MCP server. Neither has been seen working there (see `docs/FINAL-GATE-2026-12-02.md`).
* That the repair engine is correct. The audit found one repair that is wrong in general.
