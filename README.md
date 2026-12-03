# REVIVE — Migration Truth Engine
### Kiroween 2026 · Resurrection category

*Migrate anything. Trust nothing. Prove everything.*

REVIVE checks a migrated program against the **real legacy program** (the GnuCOBOL binary, or the
original JavaScript under Node.js) and decides, for every difference, whether it is

* a **regression** — the port is wrong, the release is blocked; or
* an **approved correction** — the legacy program was wrong and the port deliberately does not copy
  it. REVIVE accepts this only with proof: it re-creates *just that legacy behaviour* inside an
  isolated copy of the port, and the result must match the real legacy output **byte for byte**
  (counterfactual replay).

No expected value is written by hand or by an AI. Supported and verified pairs: **COBOL → Python**
and **JavaScript → Python**. Nothing else is claimed.

**Replay demo (recorded evidence, no execution):** https://kavitharachel.github.io/revive/ — built
from `site/` by GitHub Pages. Labelled REPLAY MODE: it shows recorded runs and never executes code.
Live execution: run `python server.py` locally (below). Screenshots: `docs/screenshots/`. Demo video: https://youtu.be/KuXEiF30j6I

## Measured results (from evidence files, not typed)

| | COBOL → Python | JavaScript → Python |
|---|---|---|
| Blind sealed-card challenge, seed 2026 | 17 of 19 regressions caught | 9 of 11 caught |
| Approved releases recognised | 6 of 6 | 4 of 4 |
| False alarms | 0 | 0 |
| Missed / held for review | M21 missed; M16, M19 held | JM12 missed; 1 held (JM3 in the 2026-11-28 run) |
| Run | 27 of 27 cards, GnuCOBOL 3.2.0, Python 3.11.9, 266.5 s | 16 of 16 cards, Node.js v24.18.0, Python 3.11.9 |
| Targeted vs random, same budget, held-out seeds 11–13 | 8/18 vs 3/18 | 13/15 vs 6/15 |
| Evidence | `evidence/challenge-results-20261203T051354Z.json`, `evidence/benchmark-discovery-cobol-python-20261129T015440Z.json` | `evidence/challenge-results-js-python-20261203T050842Z.json`, `evidence/benchmark-discovery-js-python-20261128T134436Z.json` |

Both decks were re-run in full on the current code on 2026-12-03 and give the same headline counts as the
2026-11-28/29 runs (`evidence/challenge-results-20261129T014856Z.json`, `evidence/challenge-results-js-python-20261128T133102Z.json`).
COBOL: 24 of 27 cards correct (17 regressions caught, 6 approved releases recognised, the equivalent build M18 judged
correctly), 2 held, 1 missed, 0 false alarms. The benchmark rows are from the 2026-11-28/29 benchmark runs and were not re-run.

Verification on 2026-12-03 (owner runs; the counts overlap and must not be added):

| Run | Result | Evidence |
|---|---|---|
| `python -m pytest -q` | 594 passed, 0 failed, 15 skipped | see `docs/FINAL-READINESS-2026-12-03.md` §2 for each skip |
| `python scripts\verify_all.py` (11 of the same test files, scratch copy) | 230 passed, protected files unchanged | `evidence/test-results-20261203T045906Z.json` |
| `python scripts\e2e_check.py` (real local server) | 26 of 26 | `evidence/e2e-20261203T045916Z.json` |
| `python scripts\browser_check.py --live` (Edge, real clicks and keys) | 53 of 53 | `evidence/browser-check-20261203T045523Z.json` |

## Architecture

```
 legacy program (real runtime) ─┐
                                ├─► engine.discover ─► minimise ─► compare ─► counterfactual replay ─► verdict
 port under test (Python) ──────┘    (mined boundaries,               (shadow port with one legacy   FAITHFUL /
                                      rounding ties, field sweep,      behaviour re-created; must     APPROVED_DIVERGENCE /
                                      structural cases, random)        match byte for byte)           PORT_DEFECT / UNRESOLVED
                                                                                                         │
 declared-corrections ledger (written before testing) ───────────────────────────────────────────────────┘
```

| Folder | Content |
|---|---|
| `engine/` | language-independent forensic engine: discovery, mining, comparison, replay, verdict, ledger, case files, blind challenge |
| `engine/court.py`, `assurance.py`, `copilot_fallback.py`, `loop.py`, `repair*.py`, `reverify.py`, `sbfl.py` | Migration Court rulings, Assurance report, deterministic Copilot (no AI), repair loop with independent reverification |
| `revive_mcp/` | local MCP server (stdio, five evidence-backed tools) for a Kiro Copilot session |
| `pairs/` | adapters: `cobol_invoice.py`, `js_pricing/` (legacy JS, Python port, ledger, goldens, mutants) |
| `cobol/`, `golden/`, `python/` | COBOL source + compiled binary, golden reports from real COBOL runs, the Python port (**protected**) |
| `fuzz/`, `mutations/` | COBOL-pair tools: oracle, generator, shrinker, legacy switches, mutant catalogue |
| `server.py`, `ui/seance.html` | local API and UI (127.0.0.1 only; `--hosted` mode refuses uploaded code) |
| `scripts/` | challenge runner, benchmark, e2e check, Linux gate, hook check, static-site builder |
| `site/` | static REPLAY site for GitHub Pages, generated by `scripts/build_site.py` |
| `evidence/` | every run's output, case-file bundles, ledgers, hook runs (existing files are never edited) |
| `.kiro/` | specs, steering and hooks (kept in the repository on purpose; see provenance below) |
| `deploy/` | Linux container (Debian, gnucobol3, nodejs) — prepared, not built or deployed |

## Local app: seven views and an evidence assistant

A sidebar with seven views: **Overview** (can this migration ship? the featured card 15 run), **Migration Court**
(release candidates, decision banner with the money headline, three stages: regression allegation, declared-correction
verification, final verdict; tabs for financial impact, evidence, assurance and repair), **Blind Challenge**, **Repair Studio**,
**Evidence Vault**, **Assurance** (measured results with scope, plus the frozen K6 hold-out results) and **Kiro Integration**.
The **evidence assistant** drawer answers five fixed questions from the selected evidence. It opens from the top bar,
and Escape closes it.

* Every result is labelled LIVE or REPLAY. Money is read from the two real outputs, never estimated.
* The Copilot panel is deterministic and uses **no AI model**. The Kiro Copilot (MCP, `revive_mcp/`) is a separate path; its
  recorded session is shown as REPLAY text.
* The engine never approves a release. A person decides.
* Shareable view: `http://127.0.0.1:7878/#command-center?run=<evidence id>&tab=money&q=Q3` (opens the Migration Court);
  sidebar routes `#/overview`, `#/court`, `#/challenge`, `#/repair`, `#/vault`, `#/assurance`, `#/kiro`.

Featured case (Kiro IDE agent called the REVIVE MCP tool `run_card`, run id
`challenge-results-mcp-20261202T143623Z-card-15-s2026-cobol-python`): golden tests 4 of 4 pass, yet the case is
**PORT_DEFECT**. On a 2-record input, minimised from 6 records with 19 runs of the real COBOL binary, COBOL prints grand total
999999.99 for 1 invoice and the port prints 0.00 for 0 invoices. One invoice disappears from the totals.

Recorded repair numbers (`evidence/repair-loop-*.json`, held-out seed 7): COBOL 8 of 17 regression cards got a repair
proposal that passed independent reverification, 8 had none found, 1 was rejected. JavaScript: 4 of 9, 5 none found. A proposal
still needs a human decision. An independent audit (`evidence/repair-audit-20261202T124207Z.json`, new seed 13) rebuilt all
12 proposals from the sealed port plus one edit and reverified all 12: **9 are identical to the shipped code, 2 differ in text
only, 1 behaves differently** (JavaScript: TOP LINE limited to the first 10 lines) and still passed. Passing the reverifier is
not proof of correctness; the Repair tab shows this.

Refusal-obligation experiment (K6, `evidence/refusal-obligation-*.json`, `evidence/k6-holdout-*.json`): the rule newly catches
M21 and JM12 on seed 2026 but flags four approved COBOL releases on that seed, and on 15 hold-out mutants written and frozen
before their run (`mutations/holdout.py`, `docs/reviews/K6-holdout-protocol.md`) it gains nothing. It **stays disabled**.

K6 hold-out numbers (`evidence/k6-holdout-summary-20261202T123252Z.json`, complete): 45 hold-out runs, 28 caught with the
rule off and the same 28 with it on (gained 0), 0 control false alarms. Decision recorded: `KEEP_DISABLED`.

Real-browser check: `python scripts\browser_check.py --live` drives Edge through the DevTools protocol. It uses real clicks
and keys, all seven views and the assistant drawer, keyboard and focus, 360 px, offline and slow network, and one live card.
53 of 53 passed (`evidence/browser-check-20261203T045523Z.json`), screenshots `docs/screenshots/final-*.png`. Release status
and open items: `docs/FINAL-READINESS-2026-12-03.md`. Three-minute demo: `docs/DEMO-3MIN-FINAL.md`.

## Install and run

Requirements: Python 3.11+ (standard library only; `pytest` for tests), GnuCOBOL 3.x, Node.js 18+
for the JavaScript pair.

**Windows** (`choco install gnucobol`; installs to `C:\ProgramData\chocolatey\lib\gnucobol\tools`,
or set `REVIVE_GNUCOBOL_TOOLS`):

```powershell
python -m pytest -q
python server.py                                   # http://127.0.0.1:7878/
python scripts\challenge_all.py                    # all 27 COBOL cards, one subprocess each
python scripts\challenge_all.py --pair js-python   # all 16 JavaScript cards
python scripts\benchmark_discovery.py --pair js-python
python scripts\e2e_check.py                        # starts the real server, plays a sealed card
python scripts\linux_gate.py                       # goldens, case-file bundles, smoke cards
```

**Linux** (`apt-get install gnucobol3 nodejs python3`): the same commands with `/`. The container in
`deploy/Dockerfile` runs `scripts/linux_gate.py` during its build. Linux execution has **not** been
verified on real Linux yet.

## Reproduce a published number

1. `python scripts/challenge_all.py --only M8 M12` re-runs two COBOL cards against the real binary
   (a spot-check on 2026-12-01 reproduced both recorded verdicts:
   `evidence/challenge-results-20261201T024355Z.json`).
2. `python scripts/verify_verdict.py evidence/casefiles/<file>.json` re-checks a case-file bundle.
3. `python scripts/build_site.py --check` confirms the replay site matches the committed evidence.

## Demonstration

* **Replay site** (`site/`), labelled **REPLAY MODE**, never runs code. It has the local app's layout: a sidebar with the
  same seven views, the Overview dashboard, the Migration Court and the evidence assistant drawer. Live-only actions are
  replaced by recorded evidence. It contains:
  * card 15 "can this migration ship?" (the Kiro MCP run);
  * the Migration Court with its three stages, for every case file;
  * the evidence assistant: five fixed questions with recorded answers, typed questions, refusals;
  * Repair Studio with the unsafe-proposal audit;
  * the frozen K6 hold-out results;
  * Kiro integration evidence;
  * the blind challenge for both pairs with reveal, correction vs regression on the same input, and case files with both
    real outputs;
  * business impact, the targeted-vs-random benchmark, and a downloadable evidence bundle with a SHA-256 manifest.
* **Live** (local): `python server.py`, then play a sealed card in the UI.
* Storyboard: `docs/DEMO-STORYBOARD-172S.md`.

## Development provenance (honest)

* Kiro's own agent (Kiro Crew) planned and built the first phase on 2026-11-09 (16 recorded turns).
* Most later work — the universal engine, the JavaScript pair, the blind challenge, the audits, the
  specs in `.kiro/specs/migration-court/` and `copilot-court-repair/`, and the replay site — was
  written by **Claude Code**. Under the hackathon FAQ that work does not count as Kiro use, and it is
  not presented as such.
* From 2026-12-02, Kiro's own agent in the **Kiro IDE** did the following:
  * called the REVIVE MCP tools (card 15 run above);
  * built the premium UI layer and the repair release gate;
  * fixed the seven-view browser checks;
  * re-ran the JavaScript deck (sessions `sess_756ad0bb-…` and `sess_f7cb6dec-…`).
* Kiro IDE hooks fired natively:
  * `fileEdited` re-verification (`evidence/hook-runs/*-kiro-hook.json`).
  * The `PreToolUse` guard blocked the agent's own write outside the repository (`docs/reviews/K2-native-hook-evidence.md`).
* Details and limits for each item: `docs/KIRO_USAGE.md`.

## Limits (read before judging)

* Finite testing: agreement means "no difference found on the inputs tested", not proof of
  equivalence.
* Both legacy programs were written for this project in 2026 (real GnuCOBOL and real Node.js, not
  decades-old code). No EBCDIC, COMP-3 or copybook data.
* Known blind spots: a regression whose visible effect equals a declared correction is approved
  (M21, JM12 missed); a change on the exact line a replay patches cannot be replayed (M19, JM3
  held). M16 is an equivalent change the engine could not prove equivalent (held).
* The engine was tuned against seed 2026; seed 7 and seeds 11–13 were held out.
* Both Kiro hooks have fired natively in the Kiro IDE. The guard has **not** yet been seen blocking a write to a protected
  file inside the repository; it has blocked a write outside it (`docs/reviews/K2-native-hook-evidence.md`).
* The reverifier is not a proof of correctness: one behaviour-changing JavaScript repair passed it.
* The replay site replays recorded evidence only. Its court stages and assistant answers come from the app's own pure
  functions run over the evidence files when the site is built. Some published evidence files are redacted copies (user paths
  removed); the manifest marks them.

## Documents

`docs/ARCHITECTURE.md` · `docs/BLIND-CHALLENGE.md` · `docs/UNIVERSAL-ENGINE.md` ·
`docs/TEST-REPORT.md` · `docs/KIRO_USAGE.md` · `docs/PUBLIC-RELEASE-READINESS-2026-12-01.md` ·
`docs/COMPETITIVE-MATRIX-2026-12-01.md` · `docs/GRAND-PRIZE-READINESS-2026-12-01.md` ·
`docs/DEPLOYMENT-LIVE.md` · `evidence/discrepancy-register.md`

## Licence

MIT — see `LICENSE`. Runtime dependencies are not bundled: GnuCOBOL (GPL compiler, LGPL `libcob`
runtime) and Node.js (MIT) are installed separately. The committed `cobol/invoice.exe` is a Windows
build of `cobol/invoice.cob` and needs a GnuCOBOL runtime to execute.
