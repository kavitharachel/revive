# Demo storyboard — 172 seconds (final draft 2026-12-01, Claude Code)

Rules: record only what runs on screen at that moment; every number comes from the run shown or a
named evidence file. Start the app with `python scripts/demo_session.py` (deck seed 1202) and say
once: "deck order fixed for this recording; the engine is never told what a card contains".
Card outcomes below were rehearsed twice in fresh server processes
(`evidence/demo-rehearsal-*-20261201T0616*.json`).

Status: **NOW** = works on `main` today · **K1/K2/K3/K5/K7x** = only if that Kiro task has passed
review; otherwise use the NOW alternative in the same row · **CONCEPT** = never shown as working.

| t (s) | Screen | Voice-over (approx.) | Status · fallback |
|---|---|---|---|
| 0–10 | Title on obsidian: "REVIVE — when the legacy program is wrong, prove it" | "Migration checkers call every difference a bug. Teams fix legacy bugs on purpose." | NOW |
| 10–40 | COBOL card 15: stepper runs live → minimal 2-record input → grand total 999,999.99 vs 0.00 → PORT DEFECT → reveal M8 | "A sealed build. Golden tests pass. REVIVE searches against the real GnuCOBOL binary, shrinks to two records: one invoice vanishes from the total." | NOW |
| 40–70 | Case file D5: canonical → APPROVED DIVERGENCE, replay row "STALE_FOOTER ✓ byte-exact"; then M2 on the same input → PORT DEFECT, 99.00 vs 88.00 | "Same input, two releases. One difference is an approved fix — proven by replaying only that legacy defect, byte for byte. The other has no defence." | NOW (K7c Court layout if passed) |
| 70–90 | COBOL card 02 → APPROVED DIVERGENCE → reveal FIX-PIC9_8V99_WRAP "approved correction recognised" | "And a real fix is let through — zero false alarms on ten approved releases." | NOW |
| 90–108 | JS card 12 → PORT DEFECT (5.98 vs 5.99) → reveal JM4 | "Same engine, different language: real Node.js as the oracle." | NOW |
| 108–135 | Kiro Crew chat: "Is COBOL sealed card 15 safe to release?" → tool calls `run_card`, `get_case` → answer quoting run_id and money rows | "Kiro is the copilot — but it can only answer from verification runs it executes, and it cites them." | **K1** · fallback: skip; show `.kiro/steering` + specs (NOW) |
| 135–148 | Kiro tries to edit `golden/` → guard blocks; `git diff` empty | "The agent cannot touch the oracle." | **K2** · fallback: cut |
| 148–162 | Replay site: 17/19, 9/11, 10/10, 0 false alarms; JS card 03 / COBOL card 13 shown as **MISSED** | "Measured blind on 43 builds. We publish our misses — and why." | NOW |
| 162–172 | Close: "Finite testing, not proof." Repo + Pages URLs | — | NOW |

Never shown as working unless built and reviewed: Migration Court records (K3), assurance report
(K4), repair loop, appeal (B1), release approval form (R7), Copilot sidebar inside the web app (K5/K7c),
contract-conformance gate (K6). Concept mockups (`docs/design/`) may appear only labelled CONCEPT.

## Kiro footage rules

Kiro Crew window with Kiro's own agent as provider (not `claude_code`); tool calls visible; never
show Claude Code sessions as Kiro work.
