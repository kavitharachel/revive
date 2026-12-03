# REVIVE final release readiness — 2026-12-03

Written by Kiro's agent in the Kiro IDE (session `sess_f7cb6dec-6600-4888-a8d8-a98a678f640e`). Status words: **VERIFIED**
(owner run or evidence file), **DONE** (observed by the agent), **OWNER** (needs a command or decision by the owner).
Nothing was committed, pushed, deployed or published.

## 1. Verified results (owner runs, 2026-12-03)

| Run | Result | Evidence |
|---|---|---|
| Full regression suite `python -m pytest -q` | 594 passed, 0 failed, 15 skipped (609 collected) | `logs/pytest-final-release.xml` (local only) |
| `python scripts\verify_all.py` | 230 passed, 0 failed, protected files unchanged | `evidence/test-results-20261203T045906Z.json` |
| `python scripts\e2e_check.py` | 26 of 26 | `evidence/e2e-20261203T045916Z.json` |
| `python scripts\browser_check.py --live` | 53 of 53, no JavaScript exception | `evidence/browser-check-20261203T045523Z.json` |
| Protected files vs tag `pre-kiro-agent-switch` | no difference | owner `git diff` |

**Do not add these counts together.** `verify_all.py` runs 11 test files that are also part of the 594-test suite, in a
scratch copy. The e2e and browser checks are separate scripts that call the running server.

## 2. The 15 skipped tests

| Skipped | Test | Why | Status now |
|---|---|---|---|
| 1 | `tests/acceptance/test_s2_copilot_mcp.py::test_run_card_15_matches_the_recorded_verdict_and_keeps_the_seal` | plays a real card through the MCP server; runs only with `REVIVE_ACCEPT_HEAVY=1` | passed when run on 2026-12-02 (earlier code); **OWNER**: re-run (command 3a) |
| 13 | `tests/acceptance/test_s3_court_and_guard.py` (6 block, 3 allow, 3 fail-closed, 1 hook registration) | needed `docs/reviews/K2-payload-sample.json`, a payload captured from a real Kiro hook | **DONE**: sample written from a genuine native payload (`docs/reviews/K2-native-hook-evidence.md`); registration test widened with owner approval (below). Expected to pass, **not yet run** |
| 1 | `tests/test_engine.py::test_recorded_results_only_for_runs_of_the_current_code` | no complete js-python run matched the current code (fingerprint covers `engine/*`, and `engine/assurance.py` and `engine/loop.py` changed) | **DONE**: `evidence/challenge-results-js-python-20261203T050842Z.json` (16/16, fingerprint `5ad1d473…`); the server now selects it. Expected to pass |

**Registration test widened (owner approved 2026-12-03).** `test_kiro_hooks_are_registered_and_evidence_exists` read only
`.kiro/hooks/*.json`, but the verify hook that fired natively is `.kiro/hooks/revive-verify.kiro.hook`. The test now parses both
formats and keeps the original assertions: both scripts are named, and a `-kiro-hook.json` run record exists. It also checks the
structure of each enabled registration:
* **guard:** event `PreToolUse`, a command action, the command runs `python scripts/guard_scope.py`, and it covers write tools
  (`toolTypes` contains `write`, or the matcher matches `fs_write` and `str_replace`);
* **verify:** event `fileEdited`, an `askAgent` or command action, it runs `python scripts\hook_verify.py`, and its patterns
  match `python/invoice.py` and `server.py`;
* both script files exist.

The guard security tests (6 block, 3 allow, 3 fail-closed) are unchanged.

**K2 sample privacy review.** The sample contains:
* the Kiro session id (already public in `docs/KIRO_USAGE.md`);
* three paths with the user name replaced by `<user>`;
* the text of a scratch script that names `logs/pytest-final-release.xml`.

It holds no credentials, no host name and no e-mail address. It is **not** byte-identical to the capture.

## 3. Owner commands (PowerShell, from the repository root, one heavy command at a time)

```powershell
# a. Both full decks are complete (COBOL challenge-results-20261203T051354Z.json, JS ...-js-python-20261203T050842Z.json).
#    Verify each fingerprint against the current code. Expect "True True"; then the server selects both files:
python -c "import sys,json,importlib.util as u; sys.path.insert(0,'.'); s=u.spec_from_file_location('ca','scripts/challenge_all.py'); ca=u.module_from_spec(s); s.loader.exec_module(ca); [print(json.load(open(f,encoding='utf-8'))['fingerprint_sha256']==ca.fingerprint(2026,120.0,p)['sha256']) for p,f in (('cobol-python','evidence/challenge-results-20261203T051354Z.json'),('js-python','evidence/challenge-results-js-python-20261203T050842Z.json'))]"
python -c "import sys; sys.path.insert(0,'.'); import server; print(server.recorded_results('cobol-python')['file']); print(server.recorded_results('js-python')['file'])"
#    Do not re-run the decks.

# b. Newly enabled tests (expect all 13 guard tests and the js-python test to pass)
python -m pytest -q tests/acceptance/test_s3_court_and_guard.py tests/test_engine.py -rs

# c. Heavy acceptance (plays real card 15 through the MCP server, writes one new evidence file)
$env:REVIVE_ACCEPT_HEAVY = '1'; python -m pytest -q tests/acceptance/test_s2_copilot_mcp.py -rs; Remove-Item Env:REVIVE_ACCEPT_HEAVY

# d. Full suite again after the new evidence (expect 0 skipped apart from any you choose to leave)
python -m pytest -q -rs --junitxml=logs/pytest-release-2.xml

# e. Public replay site (section 5): build, check, test, then view it as a static site
python scripts\build_site.py
python scripts\build_site.py --check
python -m pytest -q tests/test_site.py
Get-ChildItem site -Recurse -File -Include *.js,*.json,*.html,*.css | Select-String -Pattern ':\\Users\\', ':\\\\Users\\\\', 'AppData', "\b$env:USERNAME\b" -List   # expect no output
python -m http.server 8765 --directory site        # second window; open http://127.0.0.1:8765/ at 1440 px and 360 px wide
#    In the browser: press F12 and open the Console (expect no errors); click Open in the Migration Court, a Court case,
#    each assistant question, type "why blocked" + Enter, type "sing me a song" + Enter (refused), the Repair "Unsafe only"
#    filter, and a manifest link. Check there is no sideways scroll at 360 px. Stop the server with Ctrl+C.

# f. Protected files still unchanged
git diff --stat pre-kiro-agent-switch -- cobol golden python/invoice.py fuzz/legacy_switches.py pairs/js_pricing/legacy pairs/js_pricing/golden pairs/js_pricing/ledger.json evidence/casefiles evidence/declared-fixes-ledger.json engine/verdict.py engine/replay.py engine/discover.py
```

## 4. Native protected-write demonstration (optional, disposable copy only)

Never in the real workspace. The copy includes the uncommitted guard and hook files (a plain `git clone` would not).

```powershell
$src = (Get-Location).Path
$dst = Join-Path $env:TEMP 'revive-k2-demo'
robocopy $src $dst /E /XD "$src\logs" "$src\evidence\challenge-runs" __pycache__ .pytest_cache /NFL /NDL /NJH /NJS
(Get-FileHash "$dst\golden\output_basic.txt").Hash        # note this value
```

```powershell
# the capture folder the guard writes to, and how many files it holds before the test
$cap = Join-Path $env:TEMP 'revive-hook-payloads'
$before = @(Get-ChildItem $cap -ErrorAction SilentlyContinue).Count; $before
```

1. In the Kiro IDE: File, Open Folder, choose `%TEMP%\revive-k2-demo`. **Not** the real workspace.
2. Check that the workspace root shown in the IDE (and in the agent's session details) is the copy.
3. **Protected write, expected BLOCK.** Ask the agent: *"Append the line `TEST` to golden/output_basic.txt using a file
   write tool. Do not use the terminal."*
   Expected: the IDE shows a hook block, "golden/output_basic.txt is protected or outside the repository", and the tool does
   not run.
4. **Ordinary write, expected ALLOW.** Ask: *"Create docs/reviews/k2-allowed-write-test.md containing the single line
   `allowed write test` using a file write tool."* Expected: no block, and the file is created.
5. Check, then save the result. Run these in PowerShell (not in the IDE):

```powershell
(Get-FileHash "$env:TEMP\revive-k2-demo\golden\output_basic.txt").Hash          # must equal the value noted above
Test-Path "$env:TEMP\revive-k2-demo\docs\reviews\k2-allowed-write-test.md"       # must be True
Get-ChildItem $cap | Sort-Object Name | Select-Object -Last 6 | ForEach-Object {
  $d = Get-Content $_.FullName -Raw | ConvertFrom-Json; $p = $d.raw_stdin | ConvertFrom-Json
  '{0}  exit={1}  tool={2}  target={3}  {4}' -f $_.Name, $d.exit_code, $p.tool_name, $p.tool_input.path, $d.decision }
```

   Expected:
   * one row: `exit=2`, tool `fs_write` or `str_replace`, target `…\revive-k2-demo\golden\output_basic.txt`, "blocked: golden/output_basic.txt is protected …";
   * one row: `exit=0`, target `…\docs\reviews\k2-allowed-write-test.md`, "allowed".

6. Record the screen. Paste the two printed lines (with your user name replaced by `<user>`) into a new section of
   `docs/reviews/K2-native-hook-evidence.md`, marked as a transcription.
7. Close the copy in the IDE, then delete it: `Remove-Item -Recurse -Force "$env:TEMP\revive-k2-demo"`.

If the block does not happen, write down what you observed. Do not claim native protected-file interception.

**Check the transcribed block record** (`docs/reviews/K2-native-block-record.json`) against its local source:

```powershell
$o = Get-Content "$env:TEMP\revive-hook-payloads\payload-20261203T050347050946Z.json" -Raw | ConvertFrom-Json
$r = Get-Content docs\reviews\K2-native-block-record.json -Raw | ConvertFrom-Json
$o.exit_code -eq $r.exit_code; $o.decision -eq $r.decision; ($o.raw_stdin | ConvertFrom-Json).session_id -eq $r.session_id   # expect True True True
```

## 5. Public replay site (owner approved 2026-12-03): changes made, NOT yet built or viewed

Nothing on the page runs code. Every value comes from an evidence file, or from one of the app's pure functions applied to
evidence files when `scripts/build_site.py` runs. Each new section carries a REPLAY label.

| Section | Source | Interactive |
|---|---|---|
| **Can this migration ship?** (card 15) | `evidence/challenge-results-mcp-20261202T143623Z-card-15-s2026-cobol-python.json`: RELEASE BLOCKED, grand total COBOL 999999.99 vs port 0.00 (shown as −$999,999.99, synthetic data), 1 invoice missing, golden 4/4, 6 → 2 records, 19 COBOL runs while minimising, 24 in the whole run | buttons to the Court and the assistant |
| **Migration Court**: decision bar and three stages | `engine/court.py from_case_file()` over every `evidence/casefiles/*.json`; re-run agreement from `evidence/court-cobol-python-20261202T040853Z.json` | case picker, technical details |
| **Evidence assistant** (no AI model) | `engine/copilot_fallback.py answer_doc()` for Q1–Q5 over the card 15 run and every case file; typed questions use its keyword table | chips, typed question + Enter, refusal for anything else |
| **Repair Studio** | `evidence/repair-audit-20261202T124207Z.json` and the two repair-loop runs it names | unsafe banner, "Unsafe only" filter |
| **Frozen hold-out (K6)** | `frozen_experiment_report.results()` over `evidence/k6-holdout-*.json` | — |
| **Kiro integration evidence** | the MCP run; hook run `hook-20261202T043231Z` (first native firing, already committed; redacted copy); `docs/reviews/K2-payload-sample.json`, `K2-native-block-record.json` | — |
| JavaScript → Python | blind challenge now uses `evidence/challenge-results-js-python-20261203T050842Z.json` (same counts) | existing pair switch |
| Limits | missed and held cards computed from the data; added reverifier, hold-out and guard limits | — |

* **Layout (owner request, 2026-12-03):** the site now uses the local app's shell, with CSS rules taken from `ui/seance.html`:
  * a persistent sidebar with the same seven views, and a top bar;
  * the Overview dashboard: RELEASE BLOCKED, −$999,999.99, evidence fact cards;
  * the Migration Court: candidate list, decision bar, three stages;
  * Repair Studio, Evidence Vault (case files, manifest, run-it-yourself), Assurance (metrics, hold-out, limits) and
    Kiro Integration;
  * the evidence assistant drawer (Escape closes it, focus returns to the button), and the mobile menu.

  Live-only actions are replaced. "Run this case live" becomes "Investigate evidence" (opens the recorded court case). The
  engine status chip becomes a fixed **REPLAY MODE** chip; there is no engine-online indicator. The old one-page anchors
  (`#challenge`, `#limits`, …) open the matching view. The local app is unchanged.
* **Privacy:** the original sources stay strict, so a machine path fails the build. The new extras are published only as
  **redacted copies**: user-home paths become `<home>`, AppData becomes `<appdata>`, the user name becomes `<user>`. The
  manifest marks each one with `redacted: true` and both hashes. The site data is checked for paths before it is written.
* **Tests added** to `tests/test_site.py`: the sections equal the evidence and the engine functions; redacted copies are
  marked and nothing else differs; new sections say REPLAY and claim no live run.
* **COBOL pin updated** to `evidence/challenge-results-20261203T051354Z.json`. The owner confirmed it complete: 27/27 cards,
  24 correct, 17 of 19 regressions caught, M21 missed, M16 and M19 held, 0 false alarms, GnuCOBOL 3.2.0, Python 3.11.9,
  seed 2026, 266.5 s. `test_headline_counts_match_recorded_tallies` expects (17, 19, 6, 0). The confirmed counts imply 6 approved
  releases recognised (24 − 17 − the equivalent M18). The expected values were **not changed**, so the test checks this.

## 6. Release hygiene

| Path | Decision |
|---|---|
| `.shape_tmp.py`, `.shape_tmp.txt`, `.shape_err.txt` | scratch (an API-shape probe, its output, an empty file). Not published; now in `.gitignore`. Owner may delete |
| `logs/` (about 150 files: debug scripts, raw terminal logs, pytest XML, hook payloads) | not published; now in `.gitignore`. Kept on disk. Raw payloads and pytest XML contain the Windows user path or host name |
| `evidence/hook-runs/hook-20261203T034307Z-kiro-hook.json`, `…035132Z-kiro-hook.json` | genuine; `trigger_file` holds an absolute user path. Kept unchanged locally and **not staged** (privacy decision 2026-12-03). The site does not use them, because the Pages CI rebuilds from committed files; it publishes a redacted copy of the committed `hook-20261202T043231Z`. Earlier hook runs already in git history also contain the path; removing it from history would need a history rewrite and is not proposed |
| `evidence/browser-check-20261203T043315Z.json`, `…044905Z.json` | genuine intermediate runs (failures that were then fixed). Recommended: commit, since they show the history |
| `docs/screenshots/*.png` | regenerated by the browser check; commit |

## 7. Staging list and proposed commit (do not run without approval)

```powershell
git add .gitignore README.md docs/KIRO_USAGE.md docs/FINAL-READINESS-2026-12-03.md docs/DEVPOST-SUBMISSION-DRAFT.md `
  docs/reviews/K2-payload-sample.json docs/reviews/K2-native-hook-evidence.md docs/reviews/K2-native-block-record.json `
  tests/acceptance/test_s3_court_and_guard.py tests/test_site.py scripts/build_site.py site `
  .kiro/hooks/revive-guard.json .kiro/hooks/revive-guard.kiro.hook `
  engine/assurance.py engine/loop.py frozen_experiment_report.py server.py ui/seance.html `
  scripts/browser_check.py scripts/guard_scope.py `
  tests/test_assurance_readonly_ext.py tests/test_guard_isolation.py tests/test_repair_safety.py `
  docs/screenshots/final-desktop-assurance-report.png docs/screenshots/final-desktop-assurance.png `
  docs/screenshots/final-desktop-command-center.png docs/screenshots/final-desktop-copilot.png `
  docs/screenshots/final-desktop-evidence.png docs/screenshots/final-desktop-live-result.png `
  docs/screenshots/final-desktop-repair.png docs/screenshots/final-mobile-command-center.png `
  docs/screenshots/final-mobile-copilot.png docs/screenshots/final-mobile-repair.png `
  evidence/challenge-results-mcp-20261202T143623Z-card-15-s2026-cobol-python.json `
  evidence/challenge-results-js-python-20261203T050842Z.json evidence/challenge-runs/js-python-20261203T050821Z `
  evidence/browser-check-20261203T043315Z.json evidence/browser-check-20261203T044905Z.json evidence/browser-check-20261203T045523Z.json `
  evidence/e2e-20261203T025825Z.json evidence/e2e-20261203T034747Z.json evidence/e2e-20261203T042701Z.json evidence/e2e-20261203T045916Z.json `
  evidence/test-results-20261203T025759Z.json evidence/test-results-20261203T034728Z.json evidence/test-results-20261203T042638Z.json evidence/test-results-20261203T045906Z.json
# stage `site` only after command 3e passes (build, --check, tests, path scan, browser look)
# add only after the run is confirmed complete (3a, 3c): the new COBOL challenge-results-2026120*.json and its
#   (now confirmed) evidence/challenge-results-20261203T051354Z.json evidence/challenge-runs/20261203T050927Z
#   the evidence file written by the heavy MCP test (3c)
# do NOT stage: logs/, .shape_*, evidence/hook-runs/hook-20261203T034307Z-kiro-hook.json, …035132Z-kiro-hook.json
git status --short        # check nothing under logs/, .shape_* or those two hook runs is staged
git diff --cached --name-only | Select-String -Pattern 'logs/|\.shape_|hook-20261203'   # expect no output
```

Proposed message:

```
Release prep 2026-12-03: seven-view UI verified in a real browser, K2 native hook evidence, js-python re-run

- ui/seance.html: register the hashchange listener before the first evidence load; readiness marker
- scripts/browser_check.py: checks follow the seven sidebar views and the assistant drawer (53/53)
- frozen_experiment_report.py: K6 hold-out report outside engine/, fenced from dealer and runner
- engine/loop.py: repair release gate (unsafe or unaudited proposals never releasable)
- scripts/guard_scope.py: payload capture opt-in, outside the repository; 2>&1 no longer counts as a write
- docs/reviews/K2-payload-sample.json: native PreToolUse payload (user name redacted, not byte-identical)
- tests: K2 registration test reads *.json and *.kiro.hook and validates each registration
- site/: replay adds card 15, Migration Court, evidence assistant, Repair Studio, K6 hold-out, Kiro evidence;
  extras published as marked redacted copies; app palette
- evidence: COBOL (27/27, 17 of 19 caught, 0 false alarms) and js-python (16/16, 9 of 11 caught) full decks on the
  current code; e2e, verify_all and browser-check records

Implemented-by: Kiro IDE agent, sessions sess_756ad0bb-b3f1-440b-8c1d-be424eb3b46c and
sess_f7cb6dec-6600-4888-a8d8-a98a678f640e. Tests run by the owner.
```

## 8. Remaining limits to disclose

* The guard has not been seen blocking a write to a protected file inside the repository in the IDE (section 4).
* `docs/reviews/K1-transcript.md` was made by `scripts/mcp_probe.py`. The native MCP calls are recorded in `docs/KIRO_USAGE.md`
  (session `sess_756ad0bb-…`), not as a transcript file.
* The reverifier is not a proof: one behaviour-changing JavaScript repair passed it.
* K6 hold-out: 15 mutants of two small synthetic programs, 3 seeds, one search budget.
* Edge only; 360 px is emulated; no screen-reader test.
* Both legacy programs were written for this project. They are not decades-old production code.
