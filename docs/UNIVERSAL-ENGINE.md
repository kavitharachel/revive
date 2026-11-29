# REVIVE — Universal Migration Truth Engine

*Migrate anything. Trust nothing. Prove everything.*

REVIVE checks a migrated program against the **real** legacy program, finds where they differ,
proves which differences are **declared corrections** and which are **unintended regressions**, and
says so when it cannot tell. Since 2026-11-28 the forensic engine is language-independent; COBOL
is one supported source language.

## Supported migration pairs (only these — nothing else is claimed)

| Pair | Legacy oracle (really executed) | Port | Cards | Status |
|---|---|---|---|---|
| `cobol-python` | `cobol/invoice.cob`, GnuCOBOL 3.2 binary | `python/invoice.py` | 27 | verified |
| `js-python` | `pairs/js_pricing/legacy/pricing.js`, Node.js (sandboxed vm) | `pairs/js_pricing/python/pricing.py` | 16 | verified |
| VBA → Python | Excel COM is present on the build machine | — | — | **assessed, not built** (needs owner to allow VBA project access) |
| Java → C#, Python 2 → 3, SQL | — | — | — | **not implemented** |

## Architecture

```
            ┌──────────────── shared forensic engine (engine/) ────────────────┐
records ──► │ discover ─► minimise ─► counterfactual replay ─► verdict ─► challenge │
            │   ▲ only run_port()      (ddmin)   (switchset + isolated worker)       │
            └───┼───────────────────────────────────────────────────────────────────┘
                │ adapter contract (engine/pairs.py)
     ┌──────────┴───────────┐                     ┌────────────────────────────┐
     │ pairs/cobol_invoice   │                     │ pairs/js_pricing/adapter    │
     │  oracle: GnuCOBOL     │                     │  oracle: Node.js vm sandbox │
     │  rules D1–D9, PIC miner│                    │  rules J1–J7, literal miner │
     │  switches, 21 mutants │                     │  switches, 12 mutants       │
     └───────────────────────┘                     └────────────────────────────┘
```

* **Shared (one implementation):** discovery loop and its blindness, coverage priority,
  delta-debugging minimisation, counterfactual decision logic, isolated `python -I` shadow worker,
  ledger validation, forensic verdict rules (rule sets read from each ledger), card table, sealing,
  reveal, outcome scoring, per-card runner and evidence files.
* **Per pair (adapter):** how to run the legacy program, record format and generators, report
  parser, rule detector, which input field a mined threshold maps to, legacy switches, mutants,
  goldens. Contract: `engine/pairs.py`; design and Phase 1 assessment:
  `.kiro/specs/universal-engine/design.md`.
* **Migration and verification are separate.** The verifier never reads the port to decide; it
  receives only a function that runs it. Expected behaviour is the real legacy output plus a
  ledger written before testing.

## Evidence that the engine is shared, not copied

* **COBOL parity:** all 27 COBOL cards re-run through the extracted engine are identical to the
  committed results on every recorded field, including every minimal counterexample
  (`evidence/challenge-results-20261128T130924Z.json` vs `…123215Z.json`).
* `tests/test_engine.py` checks that `engine/discover.py` uses only the generic pair services
  (never mutants, port sources, cards or case-file builders).

## JavaScript → Python pair

Legacy behaviours (all genuine JavaScript, executed by Node.js):

| Rule | Behaviour | Decision |
|---|---|---|
| J1 | money in IEEE-754 doubles, `Math.round(x*100)/100` | do not copy (exact decimal) |
| J2 | `Array.prototype.sort()` without comparator sorts strings: "10.10" < "4.99" | do not copy |
| J3 | `parseInt`/`parseFloat` accept prefixes ("12abc" → 12) or give NaN | refuse input |
| J4/J5/J6 | free shipping ≥ 50.00, coupon cap 30 %, empty order | preserve |
| J7 | a line before any order: `TypeError`, no output | no oracle, keep the port |

* Golden outputs captured from Node with runtime version and hashes (`scripts/js_golden.py`).
* Legacy-switch fidelity: with every non-refusal switch on, the port reproduced the real Node
  output **byte for byte on 360 of 360** inputs (300 random + 60 exact half-cent ties).
* Thresholds mined from the JavaScript source (`engine/mining.py`): `order.subtotal >= 50`
  (pricing.js:38) and `order.coupon > 30` (pricing.js:36).

### Measured blind challenge (16 cards: 11 regressions, 1 equivalent change, 4 approved releases)

| | Seed 2026 | Seed 7 (held out) |
|---|---|---|
| Results file | `evidence/challenge-results-js-python-20261128T133102Z.json` | `…-js-python-20261128T133916Z.json` |
| Regressions caught | 9 of 11 | 9 of 11 |
| Missed | JM12 | JM12 |
| Held for review | JM3 | JM3 |
| Equivalent change (JM10) | correct | correct |
| Approved releases recognised | 4 of 4 | 4 of 4 |
| False alarms | 0 | 0 |

Regressions that pass every golden test: JM1, JM3, JM7, JM8, JM12. REVIVE caught JM1 (boundary
mining at 50.00), JM7 (field sweep: `int()` accepts `1_0`) and JM8 (random) blind; JM3 held; JM12
missed. The JavaScript mutants were written before any run of this pair and no engine change was
made after seeing their results.

### The two non-catches are the same two limitation classes as COBOL

* **JM3** (banker's rounding) edits the exact line the FLOAT_MONEY switch patches, so replay cannot
  be applied (SHADOW_INVALID) and the card is held — like COBOL M19.
* **JM12** accepts 3-decimal prices that the ledger says must be refused. The engine found such an
  input (`5.555`), but the resulting difference is fully explained by a declared correction (J1),
  so it was approved — the same blind spot as COBOL M21 (a regression whose visible effect equals a
  declared correction). Fixing it needs a "release claims" statement per build; a blunt rule was
  tried on COBOL and produced false alarms (rejected, recorded).

## Benchmark: targeted discovery vs random testing (same budget, held-out seeds)

`scripts/benchmark_discovery.py`; regressions that pass every golden test; seeds 11, 12, 13 (never
used for any change); budget = the targeted schedule's own length for both (191 cases for js-python);
"found" = an input on which the port differs and no declared correction covers it (discovery's stop
rule, not the final verdict).

| js-python (`evidence/benchmark-discovery-js-python-20261128T134436Z.json`) | Targeted | Random, same budget |
|---|---|---|
| Found | **13 / 15** | 6 / 15 |
| JM1 free-shipping boundary | 3 / 3 (case 50) | 0 / 3 |
| JM7 `int()` quantity | 3 / 3 (case 116) | 0 / 3 |
| JM3 banker's rounding | 3 / 3 | 3 / 3 |
| JM8 first-line TOP LINE | 3 / 3 | 3 / 3 (same cases) |
| JM12 3-decimal prices | 1 / 3 | 0 / 3 |

Where random also finds the defect it can be earlier (median 32.5 vs 56 cases): the targeted
schedule spends cases on boundaries, ties and the field sweep.

| cobol-python (`evidence/benchmark-discovery-cobol-python-20261129T015440Z.json`) | Targeted | Random, same budget (189) |
|---|---|---|
| Found | **8 / 18** | 3 / 18 |
| M20 signed quantity (field sweep) | 3 / 3 (case 85–86) | 0 / 3 |
| M12 (structural cases) | 2 / 3 (case 162, 176) | 0 / 3 |
| M8 `>=` for `>` at 999,999.99 | 3 / 3 | 3 / 3 (same early random cases) |
| M7, M19, M21 | 0 / 3 each | 0 / 3 each |

"Found" here is discovery's stop rule only (a difference no declared correction covers). M7 and
M19 differ from COBOL only on inputs that also trigger a declared correction; in the Blind
Challenge the case file's counterfactual replay then proves M7 a regression (caught) and holds M19,
so the benchmark understates what the full pipeline does for them. M21 is the documented miss.
Where both find the defect (M8) random is as fast.

## Limits

* Two pairs, both with Python targets. A non-Python target needs its own isolated runner and switch
  mechanism.
* Both legacy programs were written for this project in 2026 (real languages, real runtimes).
* Switches are hand-written emulations; credited only on byte-exact matches; PARSE_LENIENT refuses
  NaN cases rather than emulating them.
* Search budgets are bounded; "not distinguished" never means "correct".
