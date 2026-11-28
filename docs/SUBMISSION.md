# Kiroween 2026 submission pack — REVIVE: The Séance Engine

Category: **Resurrection**.

## Rules status

The official rules page (kiroween.devpost.com/rules) returned **HTTP 403** on 2026-11-13 and again on
2026-11-15. Nothing below is verified against it. Facts gathered from secondary sources:

| Item | Value | Source | Status |
|---|---|---|---|
| Submission window | 30 Oct – 4 Dec 2026 | third-party listing (Internshala) and earlier search snippets | NOT VERIFIED |
| Deadline time | 2:00 pm PT, 4 Dec 2026 | earlier search snippet | NOT VERIFIED |
| Public repo with `/.kiro` at root, not ignored | required | earlier search snippet / 2025 rules | NOT VERIFIED |
| Demo video < 3 min, public (YouTube) | required | earlier search snippet / 2025 rules | NOT VERIFIED |
| Open-source licence visible in repo | expected | 2025 rules | NOT VERIFIED |
| App URL + Kiro usage write-up | required in 2025 | 2025 rules | NOT VERIFIED |
| Judging criteria | 2025 page mentions creativity, originality, polish ("Potential Value") | 2025 Devpost page | NOT VERIFIED |
| New project started in the window | required | 2025 rules | Files date from 2026-11-09; **no git history** yet |

**Action:** open the rules page in a signed-in browser and tick each line.

## Short description (≤ 200 characters)

> REVIVE runs a real GnuCOBOL binary beside its Python port, finds money-changing differences, and proves by counterfactual replay whether the port or the COBOL is wrong.

## Long description

**The problem.** Teams modernise COBOL with AI translators and check the result on a few sample files.
Money bugs hide in boundaries, rounding and record handling that sample files never touch.

**What REVIVE does.** It keeps the compiled COBOL program as the only oracle. Every input is run
through `invoice.exe` and the Python port, and every report field is compared and classified
(FINANCIAL, STRUCTURE, STATUS, TEXT, crash). Seeded generators produce valid and hostile invoices;
failing inputs are shrunk while staying checked against COBOL; a mutation engine proves the checks
can catch real translation mistakes.

**What it found.** Nine real differences (D1–D9). Two were port bugs and are fixed (blank record
handling; trimming). Two were unsafe inputs; the port now refuses them instead of guessing or billing
a negative amount. Five are defects in the original COBOL that REVIVE documents and deliberately does
not copy — for example, a line total of 100,000,010.00 that COBOL bills as **10.00** because its
field silently loses its top digits.

**The signature demo.** A translation with one wrong character (`>=` for `>`) passes every golden
test. REVIVE catches it on the first seeded invoice — a subtotal of exactly 999,999.99 — shrinks it to
two records and shows the 1,156,068.82 that would never be billed.

**Counterfactual replay — the oracle may be wrong, but only with proof.** For each COBOL defect the port
deliberately does not copy, REVIVE re-creates just that defect inside an isolated copy of the port. The
COBOL defect is named as the cause only if the outputs then match the real COBOL report byte for byte.
Across 2,000 seeded cases every difference was either proven this way or had no complete COBOL report to
compare (COBOL stopped early); 0 port defects, 0 unresolved. As a control, 17 of 21 deliberately broken
ports are judged PORT DEFECT by the same logic — including 959 cases where the bug hid inside an input that
also triggered a COBOL defect.

**Forensic Case File.** One click per case: a three-way verdict (FAITHFUL, PORT DEFECT, APPROVED
DIVERGENCE), the proof, money differences read only from the two reports, SHA-256 provenance, and a
bundle that `scripts/verify_verdict.py` re-checks on the judge's machine.

**Séance Trace 2.0.** "The Ghost" (COBOL) and "The Resurrection" (Python) side by side, with exact
field differences, the rule that explains them and the COBOL source line. Every result is labelled
LIVE, REPLAY or SIMULATION. Nothing is typed into the page.

## How Kiro was used — owner must confirm before submitting

Facts the agent can verify in the repo:
- `.kiro/steering/` — project identity, COBOL behaviour rules, verification protocol (with a dated
  "verified behaviour" section that corrects early wrong assumptions such as banker's rounding).
- `.kiro/specs/` — the Phase 1 flat spec (with a 2026-11-22 correction note), plus one folder per feature
  written **before** the code on 2026-11-22: `evidence-selection-fix/`, `counterfactual-replay/`,
  `forensic-case-file/` (EARS acceptance criteria, design, tasks; design changes found while building
  are recorded in the design files).
- `.kiro/hooks/revive-verify.kiro.hook` (v2) — on edits to the port or verifier, asks the agent to run
  `python scripts\hook_verify.py --trigger kiro-hook`, which logs to `evidence/hook-runs/`.
  **It was not observed firing**: the Kiro IDE is not installed on the build machine. Only manual runs
  of the check script exist. The older `auto-verify.json` is disabled and kept for history.
- Full, plain record: `docs/KIRO_USAGE.md` (Kiro Crew vs Kiro IDE, what was and was not observed).

The owner should describe, truthfully, which Kiro features (spec mode, steering, hooks, agent chat)
were used, and must not claim MCP or multi-agent use unless it happened.

## Publishing checklist

| # | Step | Owner action | Status |
|---|---|---|---|
| 1 | Read official rules signed in; confirm deadline and requirements | yes | TODO |
| 2 | Review `docs/CHANGES-phaseA.md` decisions, especially D2 (resync) | yes | TODO |
| 3 | Choose the licence holder name in `LICENSE` (now "REVIVE contributors") | yes | TODO |
| 4 | `git init`, first commit (check `.kiro/` is included, `backups/` excluded) | approve | DONE (rewritten as `c000633`, local) |
| 4b | Commit the 2026-11-22 work; decide the author email | approve | DONE: local commits use the GitHub noreply address; personal email removed from unpublished history. GitHub **profile** email still public (owner setting) |
| 4c | Install the Kiro IDE, edit `python/invoice.py`, record the hook firing (`evidence/hook-runs/*-kiro-hook.json`) | yes | TODO |
| 4d | Decide whether to remove the line naming other private projects from `.kiro/steering/project.md` | yes | DONE (removed) |
| 4e | Review Blind Challenge results and limits (`docs/BLIND-CHALLENGE.md`), including M21 missed on seed 2026 | yes | TODO |
| 4f | Install Kiro IDE (`winget install Amazon.Kiro`) or Kiro CLI if Kiro usage is to be claimed | yes | TODO |
| 5 | Create public GitHub repo and push | approve | TODO |
| 6 | Restart the local server so new endpoints load; record the demo per `docs/DEMO-SCRIPT.md` | yes | TODO |
| 7 | Take the 5 screenshots listed in the demo script | yes | TODO |
| 8 | Upload the video to YouTube (public), under 3 minutes | yes | TODO |
| 9 | Decide app URL: Fly.io single machine (~US$6.70/month list price, `docs/DEPLOYMENT-LIVE.md`) or local-run instructions | approve | TODO (image not built; no Docker here) |
| 10 | Fill the Devpost form: description above, repo URL, video URL, Kiro write-up | yes | TODO |
| 11 | Submit before the deadline | yes | TODO |

## Disclosures to include

- The golden files were re-captured on 2026-11-09 20:17:56 by `scripts/run_golden.py` from the real
  COBOL binary (before the baseline). They have not changed since the 2026-11-13 baseline.
- Agreement is shown for seeded, bounded runs only. It is not a proof of full equivalence.
- D2, D3, D4, D5 and D6 are intentional differences from the COBOL output.
- The COBOL program was written for this project (2026). It is compiled and run by real GnuCOBOL 3.2.0;
  it is not decades-old production code.
- Counterfactual switches are emulations written by the project. They are credited only on a byte-exact
  match with the real binary; NUMVAL emulation is approximate (15 REFUSAL_ONLY cases).
