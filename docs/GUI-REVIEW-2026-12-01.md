# GUI review — REVIVE application (`ui/seance.html`) — 2026-12-01

Reviewer: **Claude Code**. Method: the real app (`python server.py`, LIVE local execution) driven in
Chrome at 1600 px; workflows completed end to end; colour contrast computed from the CSS tokens.
Nothing in `ui/` was changed. Fixes below are for **Kiro's native agent** (task K7, prompt at the end).

Screenshots of completed workflows (`docs/screenshots/`):

| File | What it shows (all LIVE, real GnuCOBOL / Node.js) |
|---|---|
| `app-casefile-d5-canonical-approved.jpg` | Case file D5, canonical port → **APPROVED DIVERGENCE**, PROVEN: re-creating only D5 (STALE_FOOTER) reproduces the COBOL report byte for byte; 8 counterfactual runs with shadow SHA-256 |
| `app-casefile-d5-M2-regression.jpg` | Same input, port M2 → **PORT DEFECT**, NOT_REPRODUCED by any approved behaviour; grand total COBOL 99.00 vs port 88.00 (Δ −11.00) |
| `app-cobol-challenge-progress.jpg` | COBOL blind challenge: 27 sealed cards, 7-step stepper ending PORT DEFECT / Reveal ready |
| `app-cobol-card-M15-evidence.jpg`, `app-cobol-card-M15-reveal.jpg` | Minimised 6 → 2 records, money table (±0.01), verdict, then reveal: M15 "discount amount not rounded" — CORRECT (regression caught) |
| `app-js-challenge-grid.jpg` | JavaScript pair, 16 sealed cards, stepper, live event log |
| `app-js-card-caught-JM4.jpg` | JS card: golden test fails, minimised 8 → 2 records, total 5.98 vs 5.99 → PORT DEFECT; reveal JM4 |
| `app-js-card-approved-J2.jpg` | JS card: APPROVED DIVERGENCE proven by replaying J2; reveal "corrects only J2" — CORRECT. **Shows defect G1** |
| `app-js-card-held-JM3.jpg` | JS card JM3 (banker's rounding): UNRESOLVED → HELD FOR HUMAN REVIEW (a published miss, shown honestly) |

## Findings (severity: S1 = visible error, S2 = credibility/clarity, S3 = polish)

| # | Sev | Finding | Evidence | Fix (K7) |
|---|---|---|---|---|
| G1 | **S1** | JS reveal prints "J2 (DO_NOT_COPY): **undefined**" | `ui/seance.html:1788` reads `e.cobol_behaviour`; the JS ledger field is `legacy_behaviour` | `e.cobol_behaviour ?? e.legacy_behaviour`; same audit for `cobol_lines`/`source_lines`; add a test that no rendered reveal contains "undefined" |
| G2 | S2 | Played cards all turn the same grey ✓ — the grid loses the verdict (the public replay site colours each card) | `app-js-challenge-grid.jpg` | colour + icon + label per verdict on played cards (crimson ✕ defect, gold ◆ approved, amber ? held, teal ✓ faithful) |
| G3 | S2 | Muted text contrast **3.90:1** on panels (`#7a6e68` on `#130d10`), used for most explanatory text at 0.65–0.75 rem — below WCAG AA 4.5:1 | computed from tokens | raise muted to ≥ 4.5:1 (e.g. `#9a8f88`), minimum body size 0.8 rem |
| G4 | S2 | Visual identity differs from the public site and the planned identity (obsidian `#020408`, navy, teal `#14B8A6`, gold `#D4AF37`, crimson for blocked) — app uses wine/amber séance palette | tokens `--bg #0a0608`, `--accent #c4783b` | token re-skin only (keep layout); séance wording may stay in headings, not in verdict text |
| G5 | S2 | No persistent release summary: after a run the decision (BLOCK / APPROVE / HOLD) is far down the page | full-page screenshot | sticky "Release decision" bar per pair: counts caught/approved/held/false alarms of cards played this session, from the run results only |
| G6 | S2 | Jargon on primary actions ("Perform the Séance", candle emoji buttons); enterprise reviewers must guess what runs | `app-full-1920.png` | primary labels state the action: "Run COBOL and port", "Open case file", keep theme as secondary text |
| G7 | S2 | Status pills in the header ("REPLAY VALID PASS 909/1000 MATCH", "MUTATION SCORE 100% (19/19)") are cryptic and mix replay numbers into a LIVE page | header | group under "Recorded evidence (REPLAY)" with a one-line meaning each and the evidence file name |
| G8 | S3 | "Download verdict bundle" looks disabled when enabled (outline grey) | case-file screenshot | secondary button style with ≥ 3:1 border contrast; real disabled state uses `aria-disabled` |
| G9 | S3 | Case file waits ~5–12 s with no progress indicator in the result area | observed | inline progress ("Running COBOL… replaying 8 counterfactuals") from existing events, `aria-live="polite"` |
| G10 | S3 | Panel borders 1.29:1 against panels; sections blur together on projectors/video | tokens | border ≥ 1.6:1 or 1 px lighter divider; more spacing between sections |
| G11 | S3 | Section order puts the invoice form between the challenge and the case file; the story (challenge → case file → proof) is split | page order | order: Release check → Case file → Trace → Run one input → Evidence |

Not reviewed this round: screen-reader pass, mobile layout of the app (the public replay site was
checked at 360/390 px), keyboard-only operation of the card grid.

What already meets the bar (keep): every result labelled LIVE / REPLAY; verdict colours carry text
labels; counterfactual table with shadow hashes; money table shows printed values only; sealed cards
leak nothing before reveal (e2e-tested); misses shown as HELD, never hidden.

## Kiro task K7 — exact prompt (send after K1–K6 or when chosen; with the common rules)

```
TASK K7 (spec migration-court R8, docs/GUI-REVIEW-2026-12-01.md): improve ui/seance.html only.
Fix in this order, one commit per group, stop when time runs out:
 1. G1: reveal ledger line uses e.cobol_behaviour ?? e.legacy_behaviour (and cobol_lines ?? source_lines).
    Add tests/test_ui_static.py: parse ui/seance.html, assert every ledger field the template reads
    exists in BOTH evidence/declared-fixes-ledger.json and pairs/js_pricing/ledger.json or has a
    fallback; assert the string "undefined" is never produced for a sample JS and COBOL reveal
    (render with the server's /api/challenge/reveal JSON from a real run in tests).
 2. G2: played cards show verdict colour + icon + text label.
 3. G3, G8, G10: token changes only — muted >= 4.5:1, borders >= 1.6:1 on panel; print the computed
    contrast ratios in the commit message.
 4. G4: re-skin tokens to obsidian #020408 / navy #070B14 / teal #14B8A6 / gold #D4AF37 / crimson
    #F43F5E for blocked; keep every existing control and id (e2e_check.py must stay 26/26).
 5. G5, G6, G7, G9, G11.
Never change engine/, server.py routes, evidence/ or protected files. After each group run
python -m pytest -q and python scripts/e2e_check.py and paste the outputs.
```
