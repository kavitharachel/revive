# Requirements Document — Evidence selection and Windows console fixes (bug fix)

## Introduction

Two defects were found on 2026-11-22 by verifying a fresh `git clone` of commit `2fbb263`
(`WINNER-READINESS.md`, B1 and B2).

* **B1 — stale score on every fresh clone.** `server.py` chose the "latest" evidence file by file
  modification time. `git clone` gives every file the same mtime, so the UI showed the Phase-2 mutation score
  (82.4 %, recorded with an older `invoice.py`) instead of the verified Phase-A result (100 %; 89.5 %
  oracle-only). `scripts/build_report.py` used the same rule.
* **B2 — scripts crash on a default Windows console.** Printing `é`, `→`, `—` raised `UnicodeEncodeError`
  under cp1252 (seen in `scripts/e2e_check.py`), unless `PYTHONIOENCODING=utf-8` was set.

## Requirements

### Requirement 1 — Content-based evidence selection

**User Story:** As a judge who clones the repository, I want the UI and report to show the verified result.

#### Acceptance Criteria

1. THE System SHALL NOT use file modification time to choose an evidence file.
2. WHEN several evidence files match THE System SHALL prefer, in order: the file whose recorded
   `invoice.py` SHA-256 equals the current `invoice.py`; the highest `-rN` revision; the file name.
3. THE System SHALL consider only completed mutation runs for the mutation score.
4. THE System SHALL skip unreadable files.
5. A regression test SHALL reproduce the fresh-clone condition (equal mtimes, and the stale file newest) and
   SHALL fail on the old selection code.

### Requirement 2 — UTF-8 console output

**User Story:** As a Windows user, I want every command-line tool to run on a default console.

#### Acceptance Criteria

1. WHEN any command-line entry point starts THE System SHALL reconfigure stdout and stderr to UTF-8 with
   `errors='replace'`.
2. THE System SHALL pass `PYTHONIOENCODING=utf-8` to child Python processes it starts.
3. The change SHALL NOT alter any file written by the tools.
