# Requirements Document — Counterfactual Replay

## Introduction

REVIVE classifies every difference between the compiled COBOL program (the oracle) and the Python port
against a discrepancy register (D1–D9). Until now a case counted as "explained" when its **input** contained
a trigger for some rule (`fuzz/explain.py`, input-shape analysis). That shows a rule is *present*, not that it
*caused* the observed difference: an unrelated port bug inside a case that also overflows (D5) was counted as
explained (defect B3, `WINNER-READINESS.md`).

Counterfactual Replay closes that gap. For each approved COBOL behaviour that the port deliberately does not
copy, REVIVE keeps a **legacy switch**: a small, reviewed source patch that re-creates only that COBOL
behaviour inside an isolated *shadow* copy of the port. A rule is **proven** to be the cause of a difference
only when the shadow, with that rule's switch on, reproduces the real COBOL output **byte for byte**.

Scope: the switches cover D2, D4, D4b/D6, D5 and D7/D8. D1 and D9 are already fixed (the port matches COBOL).
D3 has no oracle (COBOL stops with status 46) and is handled by a prefix check, never by a claim of proof.

Glossary: *Port* = `python/invoice.py` (or a catalogue mutant of it). *Shadow* = port source plus one or more
legacy switches, built in memory. *Oracle* = `cobol/invoice.exe`, run live.

## Requirements

### Requirement 1 — Legacy switches

**User Story:** As a verifier, I want each approved COBOL behaviour expressed as a small, reviewable patch, so
that I can re-create exactly that behaviour and nothing else.

#### Acceptance Criteria

1. THE System SHALL define each legacy switch as a fixed list of `(old, new)` source patches with an id, the
   register rules it reproduces, and the `invoice.cob` lines it imitates.
2. WHEN a switch is applied THE System SHALL require every `old` string to occur exactly once in the source,
   and SHALL mark the shadow INVALID otherwise.
3. THE System SHALL NOT accept switch patches, source text or code from a request, a file upload or a user;
   only ids from the fixed allow-list SHALL be accepted.
4. WHEN no switch is applied THE System SHALL produce output identical to the unmodified port for every input.
5. THE System SHALL NOT write any shadow source to `python/` or any other project file.

### Requirement 2 — Isolated execution

**User Story:** As the project owner, I want generated shadow code to run apart from the server and the test
process, so that a patched program can never change project files or hang the service.

#### Acceptance Criteria

1. THE System SHALL run every port and shadow variant in a separate Python process started with `-I`
   (isolated mode) and a timeout.
2. IF the worker exceeds its timeout or exits abnormally THEN THE System SHALL report the variant as an
   error and SHALL NOT report any match.
3. THE System SHALL record the SHA-256 of every shadow source that produced a result.

### Requirement 3 — Causal proof

**User Story:** As a judge, I want to see that a COBOL defect really caused a difference, not just that its
trigger appears in the input.

#### Acceptance Criteria

1. WHEN the port output equals the COBOL output byte for byte THE System SHALL report no counterfactual
   (nothing to explain).
2. WHEN the port output differs THE System SHALL run shadows with (a) the switches for the rules detected in
   the input and, if that does not reproduce COBOL, (b) all switches.
3. WHEN a shadow output equals the COBOL output byte for byte THE System SHALL report the case as PROVEN and
   SHALL list the minimal causal switch set found by leave-one-out (each listed switch is necessary).
4. IF no switch combination reproduces the COBOL output THEN THE System SHALL report the case as NOT
   REPRODUCED and SHALL NOT label it as explained.
5. IF COBOL failed (no complete report) THEN THE System SHALL NOT claim proof; it SHALL report NO ORACLE and,
   when a partial report exists, whether the port output starts with exactly that partial report.
6. WHEN the port refused the input (PY_REJECT) THE System SHALL try the NUMVAL switch and report PROVEN only
   if the shadow then matches COBOL byte for byte.

### Requirement 4 — Bounded audit over the seeded corpus

**User Story:** As a maintainer, I want the counterfactual check run over the same 2,000 seeded cases as the
fuzz runs, so that "0 unexplained" has causal meaning.

#### Acceptance Criteria

1. THE System SHALL regenerate cases with the existing seeded generator (seed 2026, 1,000 per profile).
2. THE System SHALL pause while free memory is below 700 MB and SHALL stop with a recorded reason if it does
   not recover within the wait limit.
3. THE System SHALL write a new evidence file (never overwrite; `-rN` suffix) that accounts for every case:
   FAITHFUL + PROVEN + NO ORACLE + REFUSAL + NOT REPRODUCED = executed.
4. THE System SHALL report, per case, whether the input-shape explainer and the causal proof agree.
