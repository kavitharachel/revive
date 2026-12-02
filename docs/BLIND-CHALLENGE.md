# Blind Defect Challenge — how it works and measured results

Spec: `.kiro/specs/blind-defect-challenge/` (written before the code; refinements after measured
runs are dated inside `requirements.md`).

## What a judge sees

27 sealed cards (`/api/challenge/cards`, shuffled per server start). Pick one and the engine, with
no knowledge of what is behind it:

1. runs the 4 **golden** scenarios against the hidden port;
2. **searches** against the real COBOL binary: seeded random invoices → **boundary mining** (thresholds
   read from `invoice.cob`: PIC sizes, edit masks, IF literals) → exact **rounding ties**
   (`amount × rate ≡ 5000 mod 10000`, both cent parities) → a **field-validation sweep** (one numeric
   field at a time, generic malformed tokens) → structural/adversarial batches;
3. **minimises** the failing input (delta debugging, field and number simplification), keeping only
   smaller inputs that still differ and are still not covered by a declared correction;
4. **runs both** programs again in a forensic case file, shows the **money** printed by each, and
5. gives a **verdict** from the unchanged case-file engine: FAITHFUL, APPROVED_DIVERGENCE (approved
   legacy correction, proven by counterfactual replay), PORT_DEFECT (unintended regression) or
   UNRESOLVED (held for human review);
6. only then **reveals** the card and whether the verdict matches the card's expected class.

Every stage, counter and log line in the UI comes from events the engine emits (polled every
0.7 s). Nothing is timed or animated in place of execution.

Blindness: discovery receives only `run_port(records) -> {lines, error}`; a test checks its
signature and imports. The server sends nothing that identifies the port before the run ends
(checked in `tests/test_challenge.py` and on the real server process in `scripts/e2e_check.py`).

## Cards

| Kind | Cards | Expected verdict |
|---|---|---|
| Unintended regression | 19 catalogue mutants (M1–M15, M17, M19–M21) | PORT_DEFECT |
| Equivalent change (written proof in `mutations/catalog.py`) | M16, M18 | the shipped release's verdict (APPROVED_DIVERGENCE); never "caught" |
| Approved release | `canonical` (every declared correction) and 5 `FIX-<switch>` releases (copy every COBOL behaviour except one declared correction, and refuse malformed numbers as declared) | APPROVED_DIVERGENCE |

## Measured results (real COBOL, Windows, GnuCOBOL 3.2)

Run with `python scripts\challenge_all.py [--seed N]`: one subprocess per card, each result saved
as it finishes under `evidence/challenge-runs/<UTC>/`, with a fingerprint of every source file.

| | Seed 2026 (tuned on) | Seed 7 (held out) |
|---|---|---|
| Results file | `evidence/challenge-results-20261128T123215Z.json` | `evidence/challenge-results-20261128T124923Z.json` |
| Regressions caught (PORT_DEFECT) | 17 of 19 | 17 of 19 |
| Regressions **missed** | 1 — M21 | 0 |
| Regressions **held for review** (UNRESOLVED) | 1 — M19 | 2 — M19, M21 |
| Equivalent changes | M18 correct; M16 held (UNRESOLVED) | M18 correct; M16 held (UNRESOLVED) |
| Approved releases recognised | 6 of 6 | 6 of 6 |
| **False alarms** | 0 | 0 |
| Wall time for 27 cards | 264 s | about 260 s |

Regressions that pass all 4 golden tests (golden-only testing would ship them): M7, M8, M12, M19,
M20, M21. REVIVE caught M7, M8, M12 and M20 blind on both seeds. M8: grand total COBOL 999,999.99 vs
port 0.00, minimised to 2 records.

How the first defect was found (seed 2026): golden tests for 13 cards; seeded random for M7, M8;
structural for M12; field sweep for M20.

## History of measured runs (nothing deleted)

| Results file | What it showed | Change it led to |
|---|---|---|
| `…20261128T045733Z` | M12, M20 missed; M16/M18 scored against the wrong expected class | prioritise uncovered differences; REFUSE_INPUT conformance (req 1.4); equivalent mutants expected APPROVED_DIVERGENCE |
| `…20261128T121654Z` | M20 still missed: no signed field in 40 random structural cases | field-validation sweep (req 2.2) |
| `…20261128T122250Z` | 4 FIX releases flagged PORT_DEFECT — correctly: they printed invoice 000000 where COBOL prints 000124 for `'  12A4'`; M21 missed after shrinking to a covered input | FIX releases keep the declared refusal (req 5.3); minimisation keeps "not covered" (req 3.1) |
| `…20261128T123215Z` | **final, seed 2026** (above) | — |
| `…20261128T123758Z` | rejected experiment: a rule that caught M21 flagged 4 approved releases | reverted (recorded under req 1) |
| `…20261128T124923Z` | **held-out seed 7** (above) | — |

## Limits

* **M21** undoes the D2 correction, so it copies COBOL's D2 behaviour, which an approved
  legacy-compatible release may also do. On the inputs found the two behave identically. It came
  out MISSED on seed 2026 and UNRESOLVED on seed 7. Separating them would need each release to
  state which corrections it claims.
* **M16, M19** (and M21 on seed 7) edit lines a legacy switch patches, so counterfactual replay
  cannot be applied (SHADOW_INVALID) and they are held, not counted as caught.
* The NUMVAL emulation is incomplete: for `'  12A4'` COBOL prints 000124 and the switch gives 0.
* The engine was refined three times against seed 2026. Seed 7 was not used for any change.
* Search budgets are bounded (about 190 cases per card). "Not distinguished" never means "correct".

## K6: refusal-obligation experiment (2026-12-02)

Rule tested (`engine/court.py`, flag `REFUSAL_OBLIGATION`, off): if a case's input triggers a REFUSE_INPUT rule and the port
produced output instead of refusing, rule REGRESSION. Protocol: `docs/reviews/K6-protocol.md`. Evidence:
`evidence/refusal-obligation-cobol-python-*.json`, `…-js-python-*.json`, and the summary
`evidence/refusal-obligation-summary-20261202T120213Z.json` (an earlier summary without seed 11 is kept).
Every card of both pairs, seeds 2026, 7 and 11, 60 s search budget per card, 129 card-runs.

| Seed | Newly caught | False alarms (approved release ruled REGRESSION) |
|---|---|---|
| 2026 | M21, JM12 | FIX-EDIT_7_DIGITS, FIX-NUMVAL_LENIENT, FIX-PIC9_8V99_WRAP, FIX-STALE_FOOTER |
| 7 | none (M21 is held, as without the rule) | none |
| 11 | none | none |

**Decision: the rule stays disabled** (decision rule: any false alarm keeps it off). The result also shows that the rule only changes
a ruling when discovery happens to find a case on a refusal input, which depended on the seed. (The hold-out mutants that were missing here were written, frozen and run afterwards: see the K6 hold-out section below.)

### K6 hold-out run (2026-12-02, frozen before the run)

Protocol and catalogue: `docs/reviews/K6-holdout-protocol.md`, `mutations/holdout.py` (SHA-256 recorded in the protocol; 7 COBOL and 8 JavaScript
mutants, none in a deck). Seeds 2026, 7, 11; 60 s search per run; controls = the shipped ports. Summary: `evidence/k6-holdout-summary-20261202T123252Z.json`.

| | Runs | Blocked without the rule | Blocked with the rule | Gained | Control false alarms |
|---|---|---|---|---|---|
| COBOL pair (HC1-HC7) | 21 | 17 | 17 | 0 | 0 |
| JavaScript pair (HJ1-HJ8) | 24 | 11 | 11 | 0 | 0 |

Not blocked by either variant: HC3 (seed 2026), HC7 (all seeds, ruled approved), HJ1, HJ2, HJ7 (held), HJ5 (ruled approved), HJ3 (seed 11). Two of these (HC7, HJ5)
are the same kind as M21 and JM12 (input-contract weakening), and the refusal rule does not catch them. The flag stays off.
