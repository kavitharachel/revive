# Historical case-file bundles (binary b3575ef5…)

These 12 bundles were produced on 2026-11-22 with the ORIGINAL build of `cobol/invoice.exe`
(SHA-256 `b3575ef5cf3d7f94fe21d89ae3c01d554ef6e0780b2fa6f0390e2c1e8b7cda12`). They are kept
unchanged, byte for byte, as historical evidence.

On 2026-11-28 the binary was rebuilt from the same, unchanged `cobol/invoice.cob` with a
relative source path, because the original build embedded an absolute, user-specific path.
The new build (`dee24e53…`) was shown to behave identically on 372 inputs and on all 4
golden files: `evidence/binary-equivalence-20261128T042938Z.json`
(`python scripts\compare_binaries.py OLD.exe NEW.exe`).

`scripts/verify_verdict.py` checks the binary hash recorded in a bundle, so these
bundles now report the binary as changed; that is expected. Fresh bundles for the rebuilt
binary are in `evidence/casefiles/`.
