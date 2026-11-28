# Design Document — Counterfactual Replay

## Overview

```
records ──► CobolOracle.run (LIVE, temp dir) ─────────────────────► cobol lines | error (+ partial)
        └─► shadow worker  (python -I, timeout, no writes)
              variants: ∅ (the port), S_detected, S_all, S − {s} …   ─► lines | error, shadow sha256
                                   │
                         byte-compare each variant with COBOL
                                   ▼
               proof ∈ {NONE_NEEDED, PROVEN, NOT_REPRODUCED, NO_ORACLE, REFUSAL_ONLY}
               causal switches = minimal set by leave-one-out
```

## Components and Interfaces

### `fuzz/legacy_switches.py` — the allow-list

```python
SWITCHES = {
  'MERGE_ON_HEADER': {rules: ['D2'],        cobol: 'invoice.cob:137-146', patches: [...]},
  'PIC9_8V99_WRAP':  {rules: ['D4'],        cobol: 'invoice.cob:63-64, 237-240', patches: [...]},
  'EDIT_7_DIGITS':   {rules: ['D4b','D6'],  cobol: 'invoice.cob:79, 242, 278-317', patches: [...]},
  'STALE_FOOTER':    {rules: ['D5'],        cobol: 'invoice.cob:147-148, 253-264', patches: [...]},
  'NUMVAL_LENIENT':  {rules: ['D7','D8'],   cobol: 'invoice.cob:158-161, 221-222', patches: [...]},
}
build_shadow(source, switch_ids) -> (shadow_source | None, error | None)
```

Patch content (each `old` occurs exactly once in `invoice.py`):

| Switch | Patch (shadow only) |
|---|---|
| MERGE_ON_HEADER | `if rec and rec[0] == "H":  # D2` → `if False:` — header read as an item slot and ignored |
| PIC9_8V99_WRAP | line total and subtotal kept modulo 100,000,000.00 (8 integer digits) |
| EDIT_7_DIGITS | `fmt_amt` prints `value mod 10,000,000.00` (`ZZZZZZ9.99` keeps 7 integer digits) |
| STALE_FOOTER | discount/after-discount/tax start at 0 and persist; on OVERFLOW the footer is still written with those stale values and TOTAL 0 |
| NUMVAL_LENIENT | a non-digit field is parsed leniently (spaces removed, sign dropped, fraction cut, invalid → 0) and reduced modulo 10^width instead of raising |

Rules D1 and D9 need no switch (fixed). D3 has no switch: COBOL has no complete output to match.

The NUMVAL emulation is an approximation of GnuCOBOL `FUNCTION NUMVAL`. That is safe: a switch can only be
credited when the real COBOL output is reproduced byte for byte, so a wrong approximation yields
NOT_REPRODUCED / REFUSAL_ONLY, never a false proof.

### `fuzz/shadow_worker.py` — isolated runner

* Started as `python -I fuzz/shadow_worker.py` (no user site, no `PYTHONPATH`, no cwd on `sys.path`).
* stdin JSON: `{"port": "canonical" | "M1".."M21", "jobs": [{"id", "switches": [ids], "records": [...]}]}`.
* Validates the port id against `mutations/catalog.py` and every switch id against `SWITCHES`.
* Reads `python/invoice.py`, applies the mutant then the switches in memory, `exec`s into a fresh module,
  calls `process(records)`. Caches one module per distinct switch set.
* stdout JSON: `{"port_sha256", "shadows": {key: {sha256, error}}, "results": [{id, lines, error}]}`.
* Parent enforces a timeout (default 60 s) and treats any failure as an error result.

### `fuzz/counterfactual.py` — proof logic

```python
SWITCH_FOR_RULE = {'D2': 'MERGE_ON_HEADER', 'D4': 'PIC9_8V99_WRAP', 'D4b': 'EDIT_7_DIGITS',
                   'D5': 'STALE_FOOTER', 'D6': 'EDIT_7_DIGITS', 'D7': 'NUMVAL_LENIENT',
                   'D8': 'NUMVAL_LENIENT'}
plan_variants(detected) -> list[frozenset]      # ∅, S_det, S_all, leave-one-out of both
decide(cobol_res, variant_results, detected) -> proof dict
replay_cases(cases, cobol_results, port='canonical') -> list[proof dict]   # batched worker calls
```

Decision order:

1. COBOL error → `NO_ORACLE`; `partial_prefix_agrees` = port lines start with COBOL partial lines.
2. Port (∅) equals COBOL → `NONE_NEEDED`.
3. First of S_det, S_all that reproduces COBOL → `PROVEN`; causal = {s ∈ S : S − {s} does not reproduce};
   if causal ≠ S and causal itself was not run, run it in a second batch; keep S if causal fails.
4. Port refused (RecordFormatError) and nothing reproduced → `REFUSAL_ONLY`.
5. Otherwise → `NOT_REPRODUCED`.

### `scripts/counterfactual_audit.py` — corpus run

Regenerates `make_case(2026, i, profile)` for i < count, runs COBOL once per case, then batches all
variants of 50 cases into one worker call. Memory guard: wait up to 120 s for ≥ 700 MB free, else stop with
`stop_reason`. Writes `evidence/counterfactual-<profile>-s<seed>-n<count>[-rN].json` with `accounting`,
`proof_counts`, `causal_rule_counts`, `detector_agreement` and every non-FAITHFUL case.

## Design changes made during implementation (2026-11-22)

Found by running the code against the real binary; each is covered by a test.

1. **Partial reports are an oracle too (`PARTIAL_PROVEN`).** When COBOL stops with status 46 it has
   already written part of the report. A shadow is credited if its output *starts with exactly* those lines.
   This proves the cause of the visible part only. Seen on 89 adversarial cases.
2. **D3 after a D2 merge.** `fuzz/explain.py` follows the port's reading (it stops a block at the next
   header), so it missed D3 when COBOL first swallowed a header and then ran out of records (adversarial
   case 22). Added `cobol_reads_past_eof()`, a model of COBOL's own reading loop, used only after COBOL
   failed.
3. **`SHADOW_INVALID`.** A seeded flaw can edit the very line a switch patches (M16, M19, M21). The first
   negative-control run wrongly reported those as PORT_DEFECT (M16 is a proven-equivalent mutant). Now, if
   the all-switches shadow cannot be built, "nothing reproduces COBOL" is not established and the verdict
   is UNRESOLVED. The flawed run is kept: `evidence/counterfactual-negative-control-s2026-n300.json`.
4. **`PARTIAL_NOT_REPRODUCED`.** COBOL stopped early, the lines it wrote differ from the port, and no
   switch set reproduces them.
5. **Rule narrowing.** A switch can cover two rules (NUMVAL_LENIENT: D7/D8; EDIT_7_DIGITS: D4b/D6). The
   causal rules are narrowed to those also seen in the input when they overlap.

Final proof states: `NONE_NEEDED`, `PROVEN`, `PARTIAL_PROVEN`, `NO_ORACLE`, `REFUSAL_ONLY`,
`NOT_REPRODUCED`, `PARTIAL_NOT_REPRODUCED`, `SHADOW_INVALID`.

Negative control (`scripts/counterfactual_negative_control.py`): COBOL runs once per case; every catalogue
mutant is then judged with the same verdict logic. It measures whether a real port bug can hide behind an
approved COBOL defect in the same input.

## Error Handling

* Patch target not found exactly once → shadow INVALID, recorded; it can never produce PROVEN.
* Worker timeout / crash → every job in that batch gets an error; the audit records them as NOT_REPRODUCED
  with `worker_error`, never as proven.
* Unknown switch or port id → `ValueError` before any process starts.

## Testing Strategy

* Unit: each switch applies exactly once to `invoice.py`; ∅ shadow equals the port on all golden inputs;
  unknown ids refused; worker timeout path.
* Live (COBOL): each pinned counterexample D2, D4, D4b, D5, D6, D8 is PROVEN with the expected switch; a
  mutant (M8, M2) inside a D5 case gives NOT_REPRODUCED (the hidden port bug is not explained away).
* Audit: 2 × 1,000 seeded cases; accounting must balance.
