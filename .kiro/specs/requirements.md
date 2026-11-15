# Requirements: REVIVE Invoice Processor

## Functional Requirements

### FR-01: COBOL Reference Application
The system SHALL include a compilable GnuCOBOL 3.2 program that:
- Reads fixed-width invoice records from a flat file.
- Processes one or more line items per invoice.
- Applies per-invoice discount rates.
- Computes tax on the discounted subtotal.
- Produces a formatted 80-column text report.

### FR-02: Financial Edge Cases
The COBOL program SHALL correctly handle:
- Rounding using NEAREST-EVEN (banker's rounding) via ROUNDED clause.
- Discount rates of exactly 0.00% and 99.99%.
- Discount rate > 100% (error condition).
- Quantity of 0 (warning condition).
- Negative unit price (error condition).
- Invoice total exceeding 999999.99 (overflow error).
- Customer name consisting entirely of spaces (error condition).

### FR-03: Golden Output Capture
The system SHALL capture COBOL output for three scenarios:
- basic: 3 valid invoices, no edge cases.
- edge: boundary values, rounding-sensitive amounts.
- invalid: all error/warning conditions triggered.

### FR-04: Python Modernization (Phase 2)
A Python 3.11 module SHALL reproduce COBOL output exactly for all golden cases.

### FR-05: Verification
Three test layers SHALL verify behavioral parity (see verification.md).

## Non-Functional Requirements

### NFR-01: Reproducibility
All outputs are deterministic. Given the same input, output is always identical.

### NFR-02: Isolation
The REVIVE project SHALL NOT share code, data or configuration with any other project.

### NFR-03: Documentation
All Kiro features used SHALL be documented, distinguishing implemented from planned.

### NFR-04: No External Dependencies
Phase 1 uses only GnuCOBOL, Python standard library, and Git. No pip installs.
