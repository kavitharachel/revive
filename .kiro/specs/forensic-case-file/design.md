# Design Document — Interactive Forensic Case File

## Overview

```
UI (Forensic Case File panel)
  │ POST /api/casefile {records, port}         (local origin only)
  ▼
server.py ── validate_records ──► fuzz/casefile.build_case_file(records, port)
                                     ├─ CobolOracle.run            LIVE
                                     ├─ counterfactual.replay_cases LIVE (shadow worker)
                                     ├─ compare.classify / diff     field deltas
                                     ├─ explain.analyze              detected rules
                                     ├─ financial_impact()           observed amounts only
                                     └─ provenance                   hashes, versions, UTC
  ◄── case file JSON (verdict, proof, causal, deltas, impact, provenance, evidence chain)
UI ── "Download bundle" (client side) ──► case-<inputsha12>.json
scripts/verify_verdict.py bundle.json ──► re-run, compare, exit 0/1
```

## Data Model (case file / bundle)

```json
{
  "schema": "revive.casefile/1",
  "mode": "LIVE", "generated_utc": "...",
  "label": "manual-d4-line-total-wraps.dat" ,
  "port": "canonical",
  "input": {"records": [...], "sha256": "..."},
  "cobol":  {"mode": "LIVE", "rc": 0, "error": null, "lines": [...], "sha256": "...", "partial_lines": null},
  "python": {"mode": "LIVE", "error": null, "lines": [...], "sha256": "..."},
  "comparison": {"verdict": "FINANCIAL", "categories": [...], "diffs": [...]},
  "detected_rules": [{"rule": "D4", "records": [2], "detail": "..."}],
  "counterfactual": {"proof": "PROVEN", "causal_switches": [...], "causal_rules": [...],
                      "variants": [{"switches": [...], "matches_cobol": true, "sha256": "...", "error": null}]},
  "verdict": "APPROVED_DIVERGENCE",
  "verdict_reason": "...",
  "approvals": [{"rule": "D4", "decision": "Never copy ...", "record": "docs/CHANGES-phaseA.md"}],
  "financial_impact": {"observed": true, "basis": "...", "fields": [...], "grand_total": {...}},
  "provenance": {"sha256": {...}, "shadow_sha256": {...}, "python": "3.11.9", "cobc": "...", "host": "local"}
}
```

## Verdict rules (`fuzz/casefile.py::forensic_verdict`)

| Condition (in order) | Verdict | Proof |
|---|---|---|
| port output == COBOL output | FAITHFUL | NONE_NEEDED |
| port error not RecordFormatError | PORT_DEFECT | — |
| COBOL error, D3 detected | APPROVED_DIVERGENCE | NO_ORACLE (+ prefix check) |
| COBOL error, no D3 | UNRESOLVED | NO_ORACLE |
| counterfactual PROVEN, all causal switches approved | APPROVED_DIVERGENCE | PROVEN |
| port refused (D7/D8), not proven | APPROVED_DIVERGENCE | REFUSAL_ONLY |
| otherwise | PORT_DEFECT | NOT_REPRODUCED |

Rows added during implementation (see `counterfactual-replay/design.md`, "Design changes"):

| Condition | Verdict | Proof |
|---|---|---|
| isolated runner failed | UNRESOLVED | (worker_error) |
| a switch cannot be applied to this port | UNRESOLVED | SHADOW_INVALID |
| COBOL stopped (D3); its written lines reproduced by approved switches | APPROVED_DIVERGENCE | PARTIAL_PROVEN |
| COBOL stopped (D3); its written lines differ and nothing reproduces them | PORT_DEFECT | PARTIAL_NOT_REPRODUCED |

D3 is also detected after the run from COBOL's own reading model when COBOL failed
(`fuzz/counterfactual.cobol_reads_past_eof`), and D6 from the port's grand total.

Note: the verdict measures behaviour against COBOL. A port that re-creates an approved COBOL defect (for
example mutant M21 re-creates D2) is FAITHFUL to COBOL on that input; the separate contract checks
(`mutations/contracts.py`) catch that it breaks an approved decision.

Approvals table (`APPROVED`): D2 → `docs/D2-DECISION.md`; D3–D8 → `docs/CHANGES-phaseA.md`. All switches
are approved; the table exists so a future, unapproved switch cannot turn a defect into a divergence.

## Financial impact

Read from the `diffs` already produced by `compare.diff_outputs`: every pair with category FINANCIAL gives
`{line, field, cobol, python, delta = python − cobol}`. The grand total is read from both `GRAND TOTAL` lines
when both exist. If COBOL or the port produced no complete report: `observed: false`, reason given, no
numbers. No projections.

## API

* `POST /api/casefile` → 200 case file; 400 invalid records/port; 403 non-local origin.
* Uses the existing `_DEMO_LOCK`-style lock so only one case file runs at a time (memory).

## UI

New section "Forensic Case File": counterexample picker (reuses `/api/counterexamples`), port picker
(canonical + M1–M21), Run button, verdict banner (green FAITHFUL, amber APPROVED_DIVERGENCE, red
PORT_DEFECT, grey UNRESOLVED), proof line, causal switch table, deltas table, financial impact, provenance
table, evidence chain list, "Download bundle".

## Verifier (`scripts/verify_verdict.py`)

Loads a bundle, compares recorded source hashes with the current files (mismatch → exit 2), re-runs
`build_case_file(records, port)`, then compares verdict, proof, causal switches, COBOL/port output hashes.
Prints a table; exit 0 only when everything matches.

## Testing Strategy

* Unit: verdict table rows with synthetic inputs (no COBOL needed).
* Live: D4 case → APPROVED_DIVERGENCE/PROVEN; golden basic → FAITHFUL; D4 case + port M8-like hidden bug →
  PORT_DEFECT; D3 → APPROVED_DIVERGENCE/NO_ORACLE; D8 → APPROVED_DIVERGENCE (refusal).
* Bundle round trip: build → save to tmp → verify_verdict exit 0; tamper a hash → exit non-zero.
* API: 400/403 paths; e2e check extended with one case file call.
