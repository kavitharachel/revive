# REVIVE: The Séance Engine
### Kiroween 2026 — Resurrection category

REVIVE moves a real GnuCOBOL invoice program to Python **and proves, with the original binary as the
judge, where the money still matches and where it does not.**

> *We do not rewrite the dead — we summon them.* The compiled COBOL program (“the Ghost”) is run on
> every test input next to the Python port (“the Resurrection”). No expected value is ever written by
> hand or by an AI.

## What it shows

| | |
|---|---|
| 🎯 Signature demo | A port with one wrong character (`>=` for `>`) passes all four golden tests. REVIVE catches it on the first seeded invoice and shows the 1,156,068.82 that would never be billed. |
| 🔍 Real differences found | 9 (D1–D9). 2 port bugs fixed, 2 unsafe inputs now refused, 5 COBOL defects documented and **not** copied — e.g. COBOL bills a 100,000,010.00 line as **10.00**. |
| 🧪 Evidence | Seeded differential fuzzing against the real binary, 21 mutants, minimised counterexamples, SHA-256 hashes. See `evidence/report.html`. |
| 🕯️ Séance Trace 2.0 | Side-by-side outputs, exact field deltas, rule + COBOL line, every result labelled **LIVE**, **REPLAY** or **SIMULATION**. |
| ⚖️ Counterfactual replay | **The oracle is allowed to be wrong — but only with proof.** For each COBOL defect the port deliberately does not copy, REVIVE re-creates *just that defect* inside an isolated copy of the port. The defect is called the cause only if the outputs then match the real COBOL report **byte for byte**. A real port bug hiding in the same input is not excused. |
| 🗂️ Forensic Case File | One click per case: three-way verdict **FAITHFUL / PORT DEFECT / APPROVED DIVERGENCE**, the proof, money differences read from both reports (never estimated), SHA-256 provenance, and a JSON bundle a judge can re-check with `scripts/verify_verdict.py`. |

Current numbers live in `evidence/report.json` / `report.html` and `docs/TEST-REPORT.md`; they are
generated from evidence files, not typed.

## Quick start (Windows)

Requirements: GnuCOBOL 3.2.0 (`choco install gnucobol`, installs to
`C:\ProgramData\chocolatey\lib\gnucobol\tools`), Python 3.11+, `pytest`. No other packages.
If GnuCOBOL lives elsewhere set `REVIVE_GNUCOBOL_TOOLS` (used by `fuzz/`; `server.py` and
`tests/test_differential.py` use the Chocolatey path).

```powershell
cd revive
.\scripts\compile.ps1                 # only if invoice.exe is missing (it is committed)
python server.py                      # http://127.0.0.1:7878/  (localhost only)
python scripts\verify_all.py          # full regression in a scratch copy, one file at a time
python fuzz\demo.py                   # signature demonstration (saves evidence/demo-*.json)
python fuzz\replay.py evidence\counterexamples\manual-d4-line-total-wraps.dat
python fuzz\casefile.py evidence\counterexamples\manual-d4-line-total-wraps.dat     # forensic verdict
python fuzz\casefile.py evidence\counterexamples\mut-M8-s2026.dat --port M8          # a seeded bug
python scripts\verify_verdict.py evidence\casefiles\case-manual-d4-line-total-wraps-canonical-14517f67a19f.json
python scripts\hook_verify.py         # the fast check the Kiro hook runs (logs to evidence/hook-runs/)
python scripts\build_report.py        # evidence/report.json + report.html
```

Heavier, bounded runs (about 2–3 minutes each; they pause if free RAM drops below 700 MB):

```powershell
python fuzz\run_fuzz.py --seed 2026 --profile valid --count 1000 --stop-on none
python fuzz\run_fuzz.py --seed 2026 --profile adversarial --count 1000 --stop-on none
python mutations\run_mutations.py --seed 2026 --valid 300 --adversarial 300 --tag phaseA
python scripts\counterfactual_audit.py --profile valid --count 1000
python scripts\counterfactual_audit.py --profile adversarial --count 1000
python scripts\counterfactual_negative_control.py --count 300
```

## Layout

```
.kiro/          steering, specs, hooks (kept in the repo on purpose)
cobol/          invoice.cob, invoice.exe, test inputs          (protected)
golden/         reports captured from real COBOL runs          (protected)
python/         invoice.py — the port
fuzz/           oracle, comparer, generator, shrinker, explainer, demo, replay,
                legacy switches, isolated shadow worker, counterfactual proof, case file
mutations/      mutant catalogue, contract checks, scored runner
tests/          4 baseline files (protected) + 7 newer files
server.py       local API (127.0.0.1 only)
ui/seance.html  Séance Trace 2.0
evidence/       every run's output, counterexamples, case-file bundles, hook runs, register, report
docs/           architecture, decisions, test report, demo script, submission pack
```

## Documents

- `docs/ARCHITECTURE.md` — components, API, execution modes, hosting options
- `docs/CHANGES-phaseA.md` — every Python change, why, and the discrepancy decisions
- `evidence/discrepancy-register.md` — D1–D9 with replay commands
- `docs/TEST-REPORT.md` — exact commands and results
- `docs/DEMO-SCRIPT.md` — 3-minute storyboard and capture instructions
- `docs/SUBMISSION.md` — description, Kiro write-up, publishing checklist
- `docs/KIRO_USAGE.md` — what Kiro / Kiro Crew did, and what was not observed
- `.kiro/specs/counterfactual-replay/`, `.kiro/specs/forensic-case-file/`, `.kiro/specs/evidence-selection-fix/` —
  requirements, design and tasks written before the code

## Limits (read before judging)

- Agreement is shown for the seeded cases that ran. It is not a proof of full equivalence.
- D2, D3, D4, D5 and D6 are **intentional** differences: the COBOL output is wrong there.
- D3 inputs make COBOL stop early (status 46). Only the lines it wrote before stopping can be compared.
- The NUMVAL emulation (D7/D8) is approximate. It counts only on a byte-exact match; otherwise the case
  is reported as a refusal that was not fully proven (`REFUSAL_ONLY`).
- Two seeded flaws (M19, M21) edit the same lines a legacy switch needs. They come out UNRESOLVED, not caught.
- The invoice program was written for this project in 2026. It is real GnuCOBOL, not decades-old code.
- The Kiro hook file follows Kiro's `when`/`then` format, but it was not seen running (no Kiro IDE on
  the build machine).
- The COBOL oracle is a local Windows binary. A static web page cannot run it and does not pretend to.

## Licence

MIT — see `LICENSE`.
