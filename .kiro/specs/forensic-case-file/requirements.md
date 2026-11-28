# Requirements Document — Interactive Forensic Case File

## Introduction

The Forensic Case File turns one input into a complete, replayable investigation: real COBOL output, real
port output, field-level deltas, counterfactual proof (see `counterfactual-replay` spec), observed financial
impact, provenance of every number, and a **three-way forensic verdict**:

| Verdict | Meaning |
|---|---|
| `FAITHFUL` | The port output equals the COBOL output byte for byte. |
| `PORT_DEFECT` | The outputs differ and no approved legacy behaviour reproduces COBOL. The port is wrong. |
| `APPROVED_DIVERGENCE` | The outputs differ only because of a COBOL behaviour the project decided not to copy (D2–D8), backed by a recorded decision and, where an oracle exists, by counterfactual proof. |

A fourth state, `UNRESOLVED`, is reserved for the case where COBOL produced no complete report **and** no
approved rule applies. It means "a human must look"; it is never counted as a pass.

## Requirements

### Requirement 1 — Live investigation

**User Story:** As a judge, I want to pick a case and see the real outputs of both programs, so that I can
check the claim myself.

#### Acceptance Criteria

1. WHEN a case is opened THE System SHALL run `cobol/invoice.exe` and the port live, in temporary folders.
2. THE System SHALL accept only records of at most 80 printable ASCII characters and at most 200 records.
3. THE System SHALL let the user choose the port under test: the canonical `python/invoice.py` or one
   catalogue mutant (M1–M21) identified by id; it SHALL NOT accept code.
4. THE System SHALL show the field-level deltas between COBOL and the port.

### Requirement 2 — Three-way verdict

**User Story:** As a reviewer, I want one clear verdict per case, so that a real port bug is never hidden by
an approved COBOL defect in the same input.

#### Acceptance Criteria

1. WHEN outputs are byte-identical THE System SHALL return `FAITHFUL`.
2. WHEN outputs differ and a shadow built only from approved switches reproduces COBOL byte for byte THE
   System SHALL return `APPROVED_DIVERGENCE` with proof `PROVEN` and the causal rules.
3. WHEN outputs differ and no approved switch set reproduces COBOL THE System SHALL return `PORT_DEFECT`,
   even if register rules are present in the input.
4. WHEN the port raises an error that is not `RecordFormatError` THE System SHALL return `PORT_DEFECT`.
5. WHEN the port refuses input (D7/D8) THE System SHALL return `APPROVED_DIVERGENCE` and state whether the
   refusal is the only difference (proof `PROVEN`) or not verified (proof `REFUSAL_ONLY`).
6. WHEN COBOL produced no complete report and D3 applies THE System SHALL return `APPROVED_DIVERGENCE` with
   proof `NO_ORACLE`; otherwise `UNRESOLVED`.
7. Every approved divergence SHALL cite its decision record (`docs/D2-DECISION.md` or
   `docs/CHANGES-phaseA.md`).

### Requirement 3 — Observed financial impact only

**User Story:** As a finance reader, I want the money difference shown, but never an invented number.

#### Acceptance Criteria

1. THE System SHALL report only amounts read from the two outputs of this run (field, COBOL value, port
   value, difference).
2. IF either program produced no complete report THEN THE System SHALL state that no financial comparison
   is possible and SHALL NOT show an amount.
3. THE System SHALL NOT show projections, annualised figures or estimates.

### Requirement 4 — Provenance

**User Story:** As an auditor, I want to know where each number came from.

#### Acceptance Criteria

1. THE System SHALL label each result `LIVE` (executed by this request) or `REPLAY` (read from a saved file).
2. THE System SHALL record SHA-256 of `invoice.cob`, `invoice.exe`, the port source, every shadow source,
   the input, and each output, plus the UTC time and the tool versions.

### Requirement 5 — Replayable bundle

**User Story:** As a judge, I want to re-check a saved verdict on my machine.

#### Acceptance Criteria

1. THE System SHALL export the case file as a JSON bundle.
2. WHEN `scripts/verify_verdict.py <bundle>` runs THE System SHALL re-execute the case live and exit 0 only
   if the verdict, proof status, causal rules and output hashes are reproduced.
3. IF a recorded source hash differs from the current file THEN the verifier SHALL report it and exit
   non-zero.

### Requirement 6 — Interactive UI

**User Story:** As a judge using the local UI, I want to open a case file in one click.

#### Acceptance Criteria

1. THE UI SHALL list saved counterexamples and let the user pick the port under test.
2. THE UI SHALL show the verdict, proof, causal switch table, deltas, financial impact, provenance and
   evidence chain, and SHALL offer the bundle for download.
3. THE UI SHALL work only against the local server (`127.0.0.1`); cross-origin requests SHALL be refused.
