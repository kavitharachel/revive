# Demo storyboard — 172 seconds (drafted 2026-12-01 by Claude Code)

Rules for recording: show only what runs on screen at recording time; every number on screen must
come from the run being shown or a named evidence file (no scripted numbers — the values in
*italics* below are placeholders to be read off the real run). Status column: **NOW** = works in
`main` today; **A1…A7** = needs that Path A task to pass review first; if it does not, use the
fallback cut (§3).

## 1. Full cut (if Path A lands)

| t (s) | Screen | Voice-over (approx.) | Status |
|---|---|---|---|
| 0–10 | Title on obsidian: "REVIVE — the dead program testifies" | "Plenty of tools compare a port with real COBOL. But what if the COBOL was wrong — and you fixed it on purpose?" | NOW |
| 10–22 | Pair selector: COBOL→Python and JavaScript→Python; sealed card 02 | "REVIVE runs the real legacy program — GnuCOBOL or Node — against the port. This build is sealed: even we don't know what changed." | NOW |
| 22–50 | Kiro Crew chat (Kiro agent) asks: "Why is this release blocked?" → MCP tool calls `run_card`, `try_case` visible → answer citing *run id*, field *TOTAL*, legacy *x* vs port *y* | "Kiro is the copilot, but it can only answer from verification runs, and it cites each one." | A2, A4 |
| 50–78 | Court view: case A (gold rail) defence admissible — replay of declared fix byte-exact → APPROVED; case B (crimson) defence inadmissible → REGRESSION; release BLOCKED | "Two differences. One is an approved correction — REVIVE proves it by replaying the legacy program with only that fix, byte for byte. The other has no defence. Blocked." | A1 (case logic NOW) |
| 78–108 | Repair: suspect line highlighted (Ochiai), one-line diff; Reverifier checklist turns PASS on seeds 41–43 it never saw; "corrections preserved ✓"; reveal: *exact restore / alternative* | "REVIVE proposes a minimal patch, then a separate process that never saw the bug re-verifies it on fresh seeds — and checks the approved fixes are still fixed." | A5 |
| 108–124 | Kiro agent tries to edit `golden/` → PreToolUse guard blocks; agent edits port → PostFileSave hook runs the challenger, `evidence/hook-runs/…kiro-hook.json` appears | "The agent can't touch the oracle, and can't grade its own work: every save triggers an independent challenger." | A0 |
| 124–146 | Blind challenge results, both pairs: COBOL 17/19, JS 9/11, approvals 10/10, false alarms 0; M21, JM12 missed (named) | "Measured blind on 43 sealed builds across two languages: zero false alarms. We publish our misses." | NOW |
| 146–162 | Assurance report (hashes, contracts, counterexamples, unresolved risks, limitations) → local approval form | "Release is a human decision, backed by a reproducible assurance report that states its own limits." | A3, R7 |
| 162–172 | Close: "Finite testing, not proof. Built with Kiro specs, hooks and MCP." + URL | — | NOW |

## 2. Kiro evidence shown

Kiro Crew chat header with the Kiro agent/model, MCP tool calls, the guard block message, the hook
evidence file. Never show Claude Code sessions as Kiro work.

## 3. Fallback cut (current product only, all NOW)

0–15 hook · 15–55 sealed card 02 BLOCKED, case file, counterexample · 55–85 card 05 APPROVED with
replay proof · 85–115 JS pair same engine (card 03) · 115–145 blind results + benchmark (JS 13/15
vs 6/15 random; COBOL 8/18 vs 3/18) · 145–172 honest limits, Kiro specs/steering, URL. In this cut
Kiro usage is limited to what is genuinely recorded and must be described as such.
