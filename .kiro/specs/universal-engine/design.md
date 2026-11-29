# Design: Universal Migration Truth Engine

> Provenance: see requirements.md (written during implementation by Claude Code, 2026-11-28).

## Phase 1 assessment (before the extraction)

Baseline: `main` at `cdd21fc` (COBOL Blind Challenge verified: seed 2026 = 17/19 regressions
caught, 1 missed, 2 held, 6/6 approved, 0 false alarms; held-out seed 7 = 0 missed, 3 held).

| Capability | Before | Language-specific part | Now |
|---|---|---|---|
| 1 Source execution | `fuzz/oracle.CobolOracle` | how to run the legacy program | pair `oracle()`; `engine/node_oracle.py` for JavaScript |
| 2 Target execution | `fuzz/shadow_worker` (hard-wired invoice.py) | port source per id | `engine/shadow_worker.py` (pair resolved by id) |
| 3 Normalisation | `fuzz/compare` (COBOL report regexes) | report line parser | pair `classify`; `engine/compare.py` + pair `parse_line` |
| 4 Rule extraction | `fuzz/explain` D1-D9 | rule detector | pair `rules_of` |
| 5 Differential comparison | `fuzz/compare.classify` | field categories | as 3 |
| 6 Discovery | `fuzz/discover` bound to COBOL | schedule, golden data | `engine/discover.py` |
| 7 Boundary mining | PIC/edit-mask miner | source syntax | COBOL miner kept; `engine/mining.mine_comparisons` for C-like/BASIC-like sources |
| 8 Minimisation | `fuzz/shrink.ddmin` (generic) + field simplifier (COBOL layout) | record layout | ddmin in engine; simplifiers per pair |
| 9 Ledger | `fuzz/ledger` (D-rules) | rule ids, switches | `engine/ledger.py` |
| 10 Counterfactual replay | `fuzz/counterfactual` bound to COBOL switches | switch patches | `engine/replay.py` + `engine/switchset.py` |
| 11 Blind challenge | `fuzz/challenge` (COBOL catalogue) | mutant catalogue | `engine/challenge.py` |
| 12 Evidence | case files | provenance fields | `engine/casefile.py` (COBOL keeps its bundle format) |
| 13 Release verdict | `fuzz/casefile.forensic_verdict` (D3/D7/D8 hard-coded) | rule sets | `engine/verdict.py`, rule sets from the ledger |

Conclusion: the forensic algorithms never inspected COBOL; they were bound to it by imports.
Extraction = parameterisation, not a rewrite. Risk control: hash-protected files untouched
(`invoice.cob/.exe/.py`, `fuzz/legacy_switches.py`, so the 12 bundles still verify) and a
byte-level parity run of all 27 COBOL cards.

## Adapter contract (engine/pairs.py `Pair`)

`id, title, source_lang, target_lang, source_file, port_file, default_plan`,
`switches` (SwitchSet), `ledger()`, `mutants`, `valid_port / port_source / fix_base /
origin_source`, `oracle()`, `run_port(port)`, `schedule(seed, **plan)`, `golden(s)`,
`rules_of(records, port_lines)`, `classify(src, port)`, `simplifiers`,
`build_case_file(records, port, label)`, `runtime_version()`.

Target ports are Python modules exposing `process(records) -> lines` and raising
`RecordFormatError` to refuse input; the shadow worker needs nothing else. A non-Python target
(e.g. C#) would need its own isolated runner and a switch mechanism for that language: not built.

## JavaScript pair

`pairs/js_pricing/`: `legacy/pricing.js` (oracle, run by Node in a vm sandbox), `python/pricing.py`
(port; every legacy behaviour isolated in one helper so switches compose), `switches.py`,
`ledger.json` (J1-J7), `mutants.py` (JM1-JM12, JM10 equivalent), goldens captured from Node with
runtime and hashes (`scripts/js_golden.py`), `adapter.py`.

## VBA (Phase 3 assessment)

Checked 2026-11-28: Microsoft Office (Click-to-Run) is installed and `Excel.Application` is
registered for COM automation, so the REAL VBA engine could be the oracle: open a macro workbook
through COM and call `Application.Run("PriceOrders", records)`, one Excel process kept warm like
the Node runner. Not built, because:

* creating the macro module programmatically needs the Office security setting "Trust access to
  the VBA project object model", which only the owner may enable (or the owner pastes one module
  into a workbook and saves it as `.xlsm` once);
* Excel is a heavy process (hundreds of MB) on an 8 GB machine, and Excel licensing/activation state
  was not checked;
* it would not fit the time box without risking the submission.

VBA is therefore not simulated and not claimed. The adapter contract above needs no change for
it: a `VbaOracle` (COM) plus a pair adapter like `pairs/js_pricing`.

### Re-assessment 2026-11-29 (owner: do not enable VBA project access or weaken Office security)

Read-only checks: Excel 16.0.20625 (x86, Click-to-Run) installed; `HKCU\...\Office\16.0\Excel\Security`
has no `AccessVBOM` or `VBAWarnings` value, i.e. the defaults (project access off). Nothing was changed.

* **Only safe route to genuine execution:** the owner opens Excel once, pastes the legacy module
  in the VBA editor and saves `legacy/pricing.xlsm` (no setting changes). REVIVE would then open
  that one hash-pinned workbook through COM and call `Application.Run`. Note: Office enables macros
  in workbooks opened by automation by default (`Application.AutomationSecurity`), so the oracle
  must refuse any workbook whose SHA-256 differs from the committed one. Not measured here.
* **Routes rejected:** writing `vbaProject.bin` by hand (MS-OVBA) — unverifiable and risky;
  VBScript/cscript or LibreOffice Basic — different languages/engines, would be simulated VBA.
* **Why not built now:** Windows + Excel only, so it cannot run in the Linux container or the
  hosted demo and judges without Excel could not reproduce it; Excel costs hundreds of MB on this
  8 GB machine; the deadline (4 Dec 2026) makes Kiro evidence the higher priority. Decision: VBA
  stays **assessed, not built**.
