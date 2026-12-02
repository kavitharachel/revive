# K6 hold-out experiment: protocol and frozen catalogue (committed BEFORE the first hold-out run)

Written 2026-12-02 in a Kiro Crew chat. Earlier K6 protocol and its timing limits: `docs/reviews/K6-protocol.md`
(its 2026 and 7 runs finished before that file was committed; the hold-out protocol below fixes this by being committed first).

## Question
The refusal-obligation rule (`engine/court.py`, flag `REFUSAL_OBLIGATION`, off) newly caught M21 and JM12 on seed 2026 in the
first experiment, and flagged four approved COBOL releases on that seed. Does it also catch regressions it was **not designed
around**, and does it cost false alarms there?

## Frozen catalogue
`mutations/holdout.py`: 7 COBOL-pair mutants (HC1-HC7) and 8 JavaScript-pair mutants (HJ1-HJ8), 15 in total.

* SHA-256 of mutations/holdout.py: `07068c3041809954deac318904834e233eeedc7392ab0dcda6ce39bc92e20c89`
* `tests/test_k6_holdout.py` fails if the file changes after this commit, if a patch no longer applies exactly once, if a patch
  or id equals one in `mutations/catalog.py` / `pairs/js_pricing/mutants.py`, or if a deck size changes (27 and 16 cards).
* The catalogue is not read by any deal, runner or server code (test), so no challenge deck, recorded count or fingerprint changes.
* None of the 15 is claimed equivalent. HC6, HC7, HJ5, HJ6 touch the numeric-input contract (REFUSE_INPUT rules D7, D8, J3),
  the area the rule is about. The others are ordinary regressions (scaling, layout, text, control totals, business constants).
* Written without running any of them and without reading the earlier K6 result rows.

## Method (`scripts/k6_holdout_experiment.py`, committed with this file)
For every mutant and for a control (the shipped port) and for seeds 2026, 7 and 11 (60 s search per run): patch the shipped port
source in memory, run the unchanged discovery against the real legacy program, judge each forwarded minimal input with the
unchanged forensic engine (`engine.source_runner.judge`), and compute the Court ruling with the obligation off and on
(`court.obligation_ruling`). No repository file is written except the evidence files. The flag in `engine/court.py` is never edited.

## Measures
* **caught without the rule**: release ruling BLOCK with the rule off. **caught with the rule**: BLOCK with it on.
* **gained by the rule**: caught with, not without. **lost**: impossible by construction; a test checks it.
* **golden tests would ship**: the mutant passed every golden scenario.
* **control false alarms**: the shipped port ruled BLOCK with the rule on.

## Decision rule (fixed now)
`ENABLE` only if all hold: the run is complete (both pairs, all seeds); the rule gains at least one hold-out catch; the controls
show zero false alarms; and the earlier K6 summary shows zero false alarms. The earlier K6 summary currently lists four, so the
flag stays off whatever the hold-out result is. The hold-out run therefore measures only whether a repaired version of the rule
would be worth building. Independent evidence of an improvement without unacceptable false alarms does not exist today.

## Not claimed
Fifteen mutants of two small synthetic programs, three seeds, one search budget. No statement about other programs.
