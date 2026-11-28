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

### Counterfactual replay and the Forensic Case File (2026-11-22)

```
records ─► invoice.exe (LIVE, temp dir) ──────────────────────────────► COBOL report (or partial + error)
        └► fuzz/shadow_worker.py  (separate `python -I` process, timeout, writes nothing)
             port  = invoice.py  [+ one catalogue mutant, by id]
             shadow = port + legacy switches (fuzz/legacy_switches.py, fixed allow-list):
               MERGE_ON_HEADER D2 · PIC9_8V99_WRAP D4 · EDIT_7_DIGITS D4b/D6 · STALE_FOOTER D5 · NUMVAL_LENIENT D7/D8
                              │ byte-for-byte comparison with COBOL
             fuzz/counterfactual.py ─► proof: NONE_NEEDED · PROVEN · PARTIAL_PROVEN · NO_ORACLE · REFUSAL_ONLY ·
                                               NOT_REPRODUCED · PARTIAL_NOT_REPRODUCED · SHADOW_INVALID
             fuzz/casefile.py ─► FAITHFUL · APPROVED_DIVERGENCE · PORT_DEFECT  (+ UNRESOLVED: needs a human)
                                 + observed money deltas + provenance hashes ─► JSON bundle
             scripts/verify_verdict.py bundle.json ─► re-run live, exit 0 only if reproduced
```

A COBOL defect is credited as the cause of a difference only when the shadow with that one behaviour
switched on reproduces the real COBOL report byte for byte. The switches are reviewed source patches; no
request can supply code. `python/invoice.py` is never modified by this path.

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
| `fuzz/legacy_switches.py` | Allow-list of approved COBOL behaviours as exact-once source patches (shadow only). |
| `fuzz/shadow_worker.py` | Runs the port / mutant / shadows in an isolated `python -I` process with a timeout. |
| `fuzz/counterfactual.py` | Proof logic: byte-exact match, leave-one-out minimal cause, partial-report prefix proof. |
| `fuzz/casefile.py` | Forensic Case File: three-way verdict, observed financial impact, provenance, bundle. |
| `fuzz/evidence_select.py` | Picks evidence files by content (invoice.py hash, revision), never by mtime. |
| `fuzz/console.py` | UTF-8 console output for every command-line tool (Windows cp1252 fix). |
| `scripts/counterfactual_audit.py` | Counterfactual + verdict over the 2 × 1,000 seeded cases; balanced accounting. |
| `scripts/counterfactual_negative_control.py` | Every catalogue mutant judged by the same verdict logic. |
| `scripts/verify_verdict.py` | Re-checks a saved case-file bundle live. |
| `scripts/hook_verify.py` | Fast check the Kiro hook runs; logs each run in `evidence/hook-runs/`. |

## API

| Method | Path | Mode | Purpose |
|---|---|---|---|
| GET | `/health` | — | COBOL and Python availability |
| POST | `/api/compare` | LIVE | Form invoice → both programs → line diff (original Phase 4.1 API) |
| POST | `/api/trace` | LIVE | Raw records → field diffs, verdict, rule explanation, record inspector |
| POST | `/api/demo` | LIVE | Signature demonstration (bounded: 40 cases, 30 shrink runs) |
| POST | `/api/casefile` | LIVE | `{records, port, label}` → Forensic Case File (one at a time; `port` = `canonical` or `M1`–`M21`) |
| GET | `/api/ports` | — | Port ids a case file can test |
| GET | `/api/evidence` | REPLAY | Saved fuzz, mutation, counterfactual and demo evidence + hashes computed now |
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
