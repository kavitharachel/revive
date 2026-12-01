# Demo recording checklist — genuine, < 3 minutes (Claude Code, 2026-12-01)

Rule: record only what runs on screen at that moment. Read numbers off the screen; never script them.

## Before recording

- [ ] `git status` clean on `main`; note the commit id (show it once in the video).
- [ ] `python -m pytest -q` passes; `python scripts/e2e_check.py` 26/26 (keep the output files).
- [ ] Fresh demo server process (see next item), LIVE banner visible. Close other heavy apps (8 GB).
- [ ] Browser at 1920×1080, zoom 110–125 % so table text is readable on YouTube; hide bookmarks bar.
- [ ] Start with `python scripts/demo_session.py` (deck seed 1202), not `server.py`: the normal server
      reshuffles cards on every start (`engine/challenge.py:70`). Seeded cards (rehearsed twice):
      COBOL 15 = M8 caught, 02 = approved fix, 04 = held, 13 = M21 missed; JS 12 = JM4 caught,
      03 = JM12 missed. Say on camera that the deck order is fixed for the recording.
- [ ] If K7a has not landed, avoid showing the JS approved-card reveal (defect G1 prints "undefined"),
      or show it and fix it before recording.
- [ ] Have `https://kavitharachel.github.io/revive/` open in a second tab (REPLAY MODE banner).

## Shot list (fallback cut — works today)

| t | Shot | Must be visible |
|---|---|---|
| 0–15 | Problem in one sentence; REVIVE title | — |
| 15–55 | COBOL: play a sealed card → stepper → minimal counterexample → money table → PORT DEFECT → reveal | LIVE badge, COBOL runs counter, reveal name |
| 55–90 | Case file D5: canonical → APPROVED DIVERGENCE (PROVEN, byte-exact replay row "STALE_FOOTER yes"); then port M2 on the same input → PORT DEFECT, Δ −11.00 | both verdicts, counterfactual table |
| 90–115 | JavaScript pair: same engine, play a card to a verdict | "real JavaScript program (Node.js)" text |
| 115–145 | Public replay site: blind results 17/19, 9/11, 10/10, 0 false alarms; misses named | REPLAY MODE banner |
| 145–172 | Honest limits + Kiro: steering/specs in `.kiro/`; **only** Kiro work that really happened (K1 transcript / K2 guard block if done) | Kiro Crew window with Kiro agent, not Claude Code |

## Kiro footage (only if K1/K2 ran on Kiro's own agent)

- [ ] Kiro Crew chat header showing the Kiro agent/provider (not `claude_code`).
- [ ] MCP tool calls `run_card` / `get_case` with the run_id quoted in the answer.
- [ ] Guard hook blocking an edit to `golden/`; `git diff` empty afterwards.
- [ ] Never show Claude Code sessions as Kiro work.

## After recording

- [ ] Watch at 1× on a phone: text legible, no personal data on screen (home path, e-mail, other tabs).
- [ ] Length < 3:00. Upload public on YouTube; paste URL into `docs/DEVPOST-SUBMISSION-DRAFT.md`.
- [ ] Keep the run outputs (`evidence/…`) from the recording session; commit them as new files.
