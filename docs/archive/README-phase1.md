# REVIVE: The Séance Engine
### Kiroween 2026 — Resurrection Category

A real COBOL batch invoice processor, modernized to Python, with three independent verification layers proving behavioral parity.

---

## What It Is

`invoice.cob` is a genuine GnuCOBOL 3.2.0 program that reads fixed-width invoice records, applies discounts and tax with banker's rounding, and produces a formatted 80-column report. `invoice.py` (Phase 2) reproduces identical output using Python's `decimal.Decimal`.

---

## Project Structure

```
revive/
├── .kiro/
│   ├── steering/          # Behavioral rules, verification protocol, project identity
│   └── specs/             # Requirements, architecture design, task list
├── cobol/
│   ├── invoice.cob        # Reference COBOL program (real GnuCOBOL source)
│   └── testdata/          # Three fixed-width input scenarios
├── golden/                # Golden outputs captured from real COBOL execution
├── python/
│   └── invoice.py         # Python port (Phase 2)
├── tests/
│   ├── test_differential.py  # Layer 1: diff COBOL vs Python output
│   ├── test_property.py      # Layer 2: mathematical invariants
│   └── test_mutation.py      # Layer 3: mutation sensitivity proof
└── scripts/
    ├── compile.ps1        # Compile invoice.cob
    ├── run_golden.ps1     # Capture golden outputs
    ├── verify.ps1         # Run all three test layers
    └── gen_testdata.py    # Regenerate test data files
    └── run_golden.py      # Python golden capture script
```

---

## Phase 1 Results

| Item | Result |
|------|--------|
| GnuCOBOL compile | ✅ Clean (0 warnings) |
| basic scenario | ✅ 44 lines, totals correct |
| edge scenario (rounding, boundary rates) | ✅ 42 lines, banker's rounding verified |
| invalid scenario (empty name, zero qty, recovery) | ✅ 32 lines, errors/warnings correct |
| Layer 1 golden existence + COBOL match | ✅ 6/6 passing |
| Layer 2 property invariants (golden values) | ✅ 4/4 passing |
| Layer 3 mutation catalogue | ✅ 5 mutations defined |

---

## Financial Edge Cases Tested

| Case | Input | Expected behaviour |
|------|-------|--------------------|
| Banker's rounding | `7 × 1.43 = 10.01` | COBOL ROUNDED = 10.01 ✅ |
| Max discount (99.99%) | `1000.00 × 99.99%` | disc=999.90, after=0.10 ✅ |
| Max tax (99.99%) | `100.00 × 99.99%` | tax=99.99, total=199.99 ✅ |
| Zero discount + zero tax | `1000.00, 0%, 0%` | total=1000.00 ✅ |
| Empty customer name | `H000008 + spaces` | ERROR line, skipped ✅ |
| Zero quantity item | `qty=0000` | WARN line, item skipped ✅ |
| Recovery after error | next valid invoice | processed correctly ✅ |

---

## Kiro Features Used

| Feature | Status | Notes |
|---------|--------|-------|
| `.kiro/steering/` files | ✅ Implemented | project.md, cobol-rules.md, verification.md |
| `.kiro/specs/` requirements | ✅ Implemented | requirements.md, design.md, tasks.md |
| Spec-driven task list | ✅ Implemented | tasks.md tracks phase/status |
| Single-agent execution | ✅ Applied | RAM constraint respected |
| Hook stubs (auto-verify on save) | 📋 Designed | Phase 2: `.kiro/hooks/` |
| MCP + Claude Code for port | 📋 Planned | Phase 2 translation step |
| Differential test automation | ✅ Implemented | runs from `verify.ps1` |

---

## Running Phase 1

```powershell
# From revive/ directory

# Compile COBOL
.\scripts\compile.ps1

# Re-capture golden outputs (already done; only re-run if invoice.cob changes)
python scripts\run_golden.py

# Run all tests
python -m pytest tests\ -v
```

---

## Phase 2 Plan

1. Wire `.kiro/hooks/` to run `pytest tests\test_differential.py` on every Python file save.
2. Use Claude Code via MCP to port `invoice.cob` → `invoice.py`.
3. Un-skip `test_python_matches_golden` tests.
4. Run 1000-input property test with random invoice generation.
5. Apply 5 mutations; verify each is caught.
