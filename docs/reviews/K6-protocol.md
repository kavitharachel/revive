# K6 protocol: refusal-obligation experiment (written BEFORE the runs)

Spec: `.kiro/specs/copilot-court-repair/requirements.md` R2.6, `tasks.md` 1.3. Code under test: `engine/court.py`
(`refusal_breach`, `obligation_ruling`, flag `REFUSAL_OBLIGATION`, default off). `engine/verdict.py` is not changed.

## Question
Can the Court close the M21 / JM12 blind spot (a regression that re-creates a declared legacy defect is ruled
APPROVED_DIVERGENCE) by one extra rule: *if a case's input triggers a REFUSE_INPUT rule and the port produced output
instead of refusing, the ruling is REGRESSION*?

## Method
For every card of both pairs and every seed, run the unchanged discovery and case-file engine
(`engine.challenge.run_card`: real legacy program, isolated port, counterfactual replay). For each case compute
`court.obligation_ruling(case_file, refuse_rules, enabled=False)` and `enabled=True`. `refuse_rules` are the ledger rules whose
declared decision is REFUSE_INPUT.

Seeds: 2026 and 7 (both pairs). Time limit per card: 60 s (recorded in each evidence file).

## Outcome classes (per card, obligation on versus off)
* **newly caught**: a regression card (not equivalent) whose card verdict was not PORT_DEFECT and becomes REGRESSION.
* **false alarm**: an approved or equivalent card that was not REGRESSION and becomes REGRESSION.
* **unchanged**: everything else.

## Decision rule (fixed in advance)
`REFUSAL_OBLIGATION` may be enabled only if, over all cards, both pairs and both seeds, **false alarms = 0** and the run is
complete. Otherwise it stays off and the numbers are published as they are. Either outcome is acceptable; hiding it is not.

## Not claimed
Results hold for these two synthetic pairs, these seeds and this search budget. A 0-false-alarm result on this deck is not proof
that the rule is safe on other programs.
