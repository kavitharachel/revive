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
| 0:00–0:15 | Title, candles | "A COBOL invoice program, compiled with the real GnuCOBOL compiler, moved to Python. How do you know the money is still right — and what if the COBOL is the one that's wrong?" |
| 0:15–0:35 | Fill the form → **Perform the Séance** | "Each run executes the real binary and the Python port. LIVE means it really ran, just now." |
| 0:35–1:10 | **Signature demonstration → Run live** | "One wrong character, `>=` instead of `>`. It passes all four golden tests. REVIVE finds a seeded invoice it gets wrong, shrinks it to 2 records: COBOL bills 1,156,068.82, the flawed port 0.00." |
| 1:10–1:55 | **Forensic Case File**: case *D4 — manual-d4-line-total-wraps* → **Open case file** | "Here the COBOL is wrong: it bills a 100,000,010.00 line as 10.00. We don't just say so. REVIVE re-creates only that COBOL defect inside an isolated copy of the port — and the outputs become identical, byte for byte. That is the proof. Verdict: approved divergence, with the decision record." |
| 1:55–2:25 | Same case, **Port under test = M2** (or `mut-M8` with M8) → Open | "Now a real bug hides inside a case that also has a COBOL defect. Re-creating the COBOL defect does not explain it, so the verdict is PORT DEFECT. A real bug can't hide behind the oracle's own bugs." |
| 2:25–2:50 (alt.) | **Blind Challenge** → pick any sealed card | "Now REVIVE doesn't know what it's testing. Behind this card is either a regression or a release with only approved corrections. Watch: golden tests, search against the real COBOL, minimise, run both, money, verdict — and only then the reveal." (Use a card from a live run; say the measured score: 17 of 19 regressions, 6 of 6 approved releases, 0 false alarms, with M21 missed or held and M16/M19 held. If the card comes out HELD or MISSED, show it — do not re-deal.) |
| 2:25–2:50 | **Evidence ledger** | "2,000 seeded cases: every one is faithful or proven approved — 0 port defects, 0 unresolved. And 17 of 21 seeded bugs are caught by the same verdict. Every number comes from an evidence file." |
| 2:50–3:00 | `.kiro/specs/` and the hook | "Specs first — requirements, design, tasks — then code. The hook re-runs this check on every edit." (Only say the hook fired if you recorded it firing.) |

## Rules for the video

- Record only real runs. Do not edit numbers in post.
- If a run is slow, cut the waiting, not the result.
- Keep SIMULATION mode off screen unless you say what it is.
- Do not show the user name, email or other personal paths beyond the project folder.

## Screenshots to capture (manual)

1. LIVE banner + form result (both panels).
2. Demonstration steps 1–6 expanded.
3. Forensic Case File for D4: APPROVED DIVERGENCE banner, the counterfactual table with the matching row,
   financial impact (COBOL 10.00 vs port 0.00).
3b. Forensic Case File for the same D5 case with port M2: PORT DEFECT.
4. Evidence ledger with the mutant table open.
5. `evidence/report.html` in the browser.

Save them as `docs/screenshots/01-live.png` … `05-report.png`. No screenshots were captured by the
agent; they must be taken by a person from a real session.
