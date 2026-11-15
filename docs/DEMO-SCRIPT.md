# Demo script (under 3 minutes) and capture instructions

## Before recording

```powershell
cd <path-to>\revive
python server.py 7878          # must be a fresh start so the new endpoints load
# open http://127.0.0.1:7878/  (open it from the server, not as a file)
```

Check the banner says **🟢 LIVE LOCAL EXECUTION** and the badge strip shows evidence numbers.
If an old server from an earlier session still holds port 7878, stop it first, or use
`python server.py 7979` and open http://127.0.0.1:7979/.

Close other apps. Record at 1920×1080, browser zoom 90%.

## Storyboard

| Time | Screen | Say |
|---|---|---|
| 0:00–0:15 | Title, candles | "This is a real 1990s-style COBOL invoice program. We moved it to Python. How do you know the money is still right?" |
| 0:15–0:40 | Fill the form → **Perform the Séance** | "Each run executes the real GnuCOBOL binary and the Python port. Same input, two ghosts, compared field by field. LIVE means it really ran." |
| 0:40–1:25 | **Signature demonstration → Run live** | "Here is a translation with one wrong character: `>=` instead of `>`. It passes all four golden tests. REVIVE generates seeded invoices, runs COBOL, finds an invoice with a subtotal of exactly 999,999.99 (3 × 333,333.33) that the flawed port refuses to bill, shrinks it to 2 records, and shows the exact field: grand total 1,156,068.82 in COBOL, 0.00 in the flawed port. The correct port then passes the same checks." |
| 1:25–2:05 | **Séance Trace** with the preloaded records → **Run live trace** | "The original isn't perfect either. 1,000 items at 100,000.01: COBOL bills 10.00. Its field is 8 digits and the top digits fall off. REVIVE names the rule, D4, and the COBOL line, 63. We did not copy this into Python." |
| 2:05–2:30 | Choose **D2 — count_more** → Load (REPLAY) → Run live | "REPLAY shows what was recorded. Run live shows today's Python. Some differences we fixed, like blank lines. Some are COBOL defects we refuse to copy, and we say so." |
| 2:30–2:50 | **Evidence ledger** | "Every number comes from an evidence file: 2,000 seeded comparisons, 21 mutants with equivalents proven, and SHA-256 hashes showing COBOL and golden files never changed." |
| 2:50–3:00 | Kiro `.kiro/` tree | "Built spec-first with Kiro: steering rules, specs, and a verify hook." |

## Rules for the video

- Record only real runs. Do not edit numbers in post.
- If a run is slow, cut the waiting, not the result.
- Keep SIMULATION mode off screen unless you say what it is.
- Do not show the user name, email or other personal paths beyond the project folder.

## Screenshots to capture (manual)

1. LIVE banner + form result (both panels).
2. Demonstration steps 1–6 expanded.
3. D4 trace: the differences table showing COBOL 10.00 vs Python OVERFLOW, plus the D4 rule card.
4. Evidence ledger with the mutant table open.
5. `evidence/report.html` in the browser.

Save them as `docs/screenshots/01-live.png` … `05-report.png`. No screenshots were captured by the
agent; they must be taken by a person from a real session.
