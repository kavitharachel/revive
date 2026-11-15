# REVIVE architecture

```
                 ┌──────────────────────── the oracle ───────────────────────┐
 input records → │ cobol/invoice.exe  (GnuCOBOL 3.2.0, compiled invoice.cob)  │ → COBOL report
                 └────────────────────────────────────────────────────────────┘
 same records  → python/invoice.py  (Decimal port)                             → Python report
                                   │
                    fuzz/compare.py  field-by-field classifier
                    MATCH · TEXT · STATUS · STRUCTURE · FINANCIAL · PY_CRASH · COBOL_FAIL
                                   │
     ┌──────────────┬──────────────┼───────────────┬──────────────────┐
 fuzz/generator  fuzz/shrink   fuzz/explain    mutations/          fuzz/demo
 seeded inputs   ddmin, keeps  D1–D9 rules     M1–M21 patched      flawed port vs
 (valid +        the oracle    with invoice.   in memory; golden,  oracle, minimise,
 adversarial)    verdict       cob citations   fuzz, footer,       re-verify fix
                                               contract kills
                                   │
                server.py (127.0.0.1 only, stdlib) → ui/seance.html (Séance Trace 2.0)
```

## Components

| Part | Job |
|---|---|
| `cobol/invoice.cob`, `invoice.exe` | The original program. Never edited. It is the only source of expected output. |
| `golden/` | Four reports captured from real COBOL runs. Never edited. |
| `python/invoice.py` | The modern port. Phase A corrections are documented in `docs/CHANGES-phaseA.md`. |
| `fuzz/oracle.py` | Runs the COBOL binary in a private temp folder; loads the port as a fresh module. |
| `fuzz/compare.py` | Parses each report line into fields and classifies every difference. |
| `fuzz/generator.py` | Deterministic seeded inputs: `random.Random(seed*1_000_003+index)`. |
| `fuzz/shrink.py` | Delta-debugging minimiser; every candidate is re-checked against COBOL. |
| `fuzz/run_fuzz.py`, `fuzz/replay.py` | Batch runs with memory guard; one-file replay. |
| `fuzz/explain.py` | Maps an input to the discrepancy rules it triggers (no per-line source mapping is claimed). |
| `fuzz/demo.py` | The signature demonstration. |
| `mutations/` | Mutant catalogue, contract checks and the scored runner. |
| `server.py` | Local API. Binds to 127.0.0.1; refuses cross-origin POSTs; 64 KB body cap; 10 s COBOL timeout. |
| `ui/seance.html` | Single-file UI. Labels every result LIVE, REPLAY or SIMULATION. |
| `scripts/verify_all.py` | Scratch-copy, one-file-at-a-time regression with hash check. |
| `scripts/build_report.py` | Builds `evidence/report.json` and `report.html` from saved evidence. |

## API

| Method | Path | Mode | Purpose |
|---|---|---|---|
| GET | `/health` | — | COBOL and Python availability |
| POST | `/api/compare` | LIVE | Form invoice → both programs → line diff (original Phase 4.1 API) |
| POST | `/api/trace` | LIVE | Raw records → field diffs, verdict, rule explanation, record inspector |
| POST | `/api/demo` | LIVE | Signature demonstration (bounded: 40 cases, 30 shrink runs) |
| GET | `/api/evidence` | REPLAY | Saved fuzz, mutation and demo evidence + hashes computed now |
| GET | `/api/counterexamples` | REPLAY | List of saved counterexamples and the rule each shows |
| GET | `/api/counterexample?file=X.dat` | REPLAY | One counterexample and its recorded outputs |

## Execution honesty

- **LIVE**: the request ran `invoice.exe` and `invoice.py` on this machine just now.
- **REPLAY**: numbers come from evidence files written by earlier real runs. Evidence made with an
  older `invoice.py` hash is flagged in the UI and report.
- **SIMULATION**: JavaScript arithmetic only, shown when no server is reachable. It makes no comparison and no
  parity claim.

## Hosting

The COBOL oracle is a Windows binary that runs locally. A static web host cannot run it, and the UI
does not pretend to. Options for a public URL (not deployed; needs owner approval):

1. **Recommended:** a small Linux container (GnuCOBOL from the distro package, `cobc -x invoice.cob`,
   `python server.py` bound behind a reverse proxy), with the golden files re-checked at start-up.
   Requires changing the bind address behind the proxy and adding rate limits.
2. **Static REPLAY site:** publish `ui/seance.html` plus `evidence/` as files; the page shows REPLAY
   and SIMULATION only and says so.
