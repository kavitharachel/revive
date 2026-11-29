"""
REVIVE language-independent forensic engine.

The engine never knows which languages it is comparing. Everything language-specific lives in a
migration *pair* (engine/pairs.py registry; adapters under pairs/ and the original COBOL modules
under fuzz/). Spec: .kiro/specs/universal-engine/.
"""
