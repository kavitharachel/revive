# REVIVE: The Séance Engine
## Kiroween 2026 — Resurrection Category

### Identity
This project modernizes a real COBOL batch invoice-processing application into Python,
with independent behavioral verification. It is a competitive Kiroween 2026 entry.

### Goals
1. Compile and run genuine GnuCOBOL source code.
2. Port the COBOL program to idiomatic Python 3.11.
3. Prove behavioral parity through three independent verification layers.
4. Document all Kiro features used: spec-driven dev, steering, hooks, MCP.

### Constraints
- Do not modify ROOTRACE, SENTINEL, or any other existing project.
- Do not install additional Python packages beyond the standard library.
- Do not push to GitHub or deploy during Phase 1.
- Single-agent execution (RAM is limited).
- All file paths are absolute; no relative path assumptions.

### Stack
- GnuCOBOL 3.2.0 (cobc.exe via Chocolatey)
- Python 3.11.9
- Git 2.56.0
- Workspace: the `revive/` project root (paths in code are built from the project root)

### Phases
- Phase 1: COBOL reference app + golden outputs + verification design (THIS PHASE)
- Phase 2: Python port via Claude Code + MCP
- Phase 3: Full three-layer verification + Kiroween submission packaging
