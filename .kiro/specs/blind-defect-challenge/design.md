# Design: Blind Defect Challenge

> Provenance: see `requirements.md`.

## Components

| Module | Role | Knows the answer? |
|---|---|---|
| `evidence/declared-fixes-ledger.json` + `fuzz/ledger.py` | Declared corrections D1-D9, validated against `explain.RULES` and `legacy_switches.SWITCHES` | No |
| `fuzz/boundary.py` | Mines thresholds from `cobol/invoice.cob`; builds boundary and rounding-tie cases | No |
| `fuzz/discover.py` | Black-box search + minimisation. Input: `run_port(records) -> {'lines','error'}` | **No** (gets a callable only) |
| `fuzz/challenge.py` | Cards, sealing, orchestration, case files, reveal | Yes (holds the card table) |
| `server.py` `/api/challenge/*` | Starts a run in a background thread; serves sealed progress | Yes, never sent before the end |
| `ui/seance.html` "Blind Challenge" | Cards, live progress, verdict, reveal | Receives only sealed data until the end |

## Ports behind cards

* `Mxx`: catalogue mutant of `python/invoice.py` (unintended regression).
* `canonical`: the release with every declared correction.
* `FIX-<SWITCH>`: a legacy-compatible build that copies every COBOL behaviour in
  `legacy_switches` EXCEPT one declared correction. Source = canonical + (all switches minus that
  one). Its counterfactual shadows are canonical + (that set union the requested switches), so a
  shadow never patches the same place twice. Expected verdict: APPROVED_DIVERGENCE proven by the
  one switch left out.

## Discovery

```
golden(4) -> random valid (seed) -> boundary mining -> rounding ties -> structural
   each case: COBOL oracle run + port run; differ? -> discrepancy(strategy, index, rules)
stop early when a discrepancy with NO ledger rule is found and minimised;
otherwise run the whole schedule (so an approved-only release is searched fully)
```

Boundary mining parses `PIC 9(n)V99` capacities, `ZZ..9.99` edit masks and the numeric literals of
IF conditions, then builds single-invoice batches whose line total, subtotal or grand total sits at
`T - 0.01`, `T`, `T + 0.01` for each threshold `T`, using qty x price factorisations that fit the
record fields (qty 4 digits, price 8 digits in cents, up to 99 items).

Rounding ties: for rate `r` (basis points, 1..9999) the exact amount is `S x r / 10000` cents.
A tie needs `S x r = 5000 (mod 10000)`; with `g = gcd(r, 10000)` a solution exists iff
`g | 5000`, and then `S = (5000/g) x inv(r/g, 10000/g) (mod 10000/g)`. The solver picks `S` in a
target range with both parities of `floor(S x r / 10000)`.

Minimisation reuses `fuzz/shrink.ddmin`, then tries numeric simplifications per field (qty -> 1,
price -> rounder values, discount/tax -> 0) keeping a change only if the predicate still holds.

## Verdict and severity

Case verdicts come from `casefile.build_case_file(records, port)` unchanged. The card verdict is the
most severe case verdict. `NOT_DISTINGUISHED` when nothing differed (expected for M16 and M18, which
the catalogue proves equivalent).

## Progress protocol

`POST /api/challenge/start {card}` -> `{run_id}` (409 if busy).
`GET /api/challenge/status?run=<id>` -> `{state, events[], result?, reveal?}`; `reveal` is present only
when `state == "done"`. Events are appended by the engine itself as it works.
