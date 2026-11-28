# Design Document — Evidence selection and Windows console fixes

## B1: `fuzz/evidence_select.py`

```python
rank(path, data, current_py_sha) = (recorded_py_sha(data) == current_py_sha,   # 1. same code
                                    revision(-rN, none = 1),                    # 2. newest rerun
                                    basename(path))                             # 3. deterministic
select(paths, current_py_sha, require=None) -> (path, data)   # max by rank, after `require` filter
```

`recorded_py_sha` reads `invoice_py_sha256` (mutation files) or `hashes_sha256["python/invoice.py"]`
(fuzz and counterfactual files). Callers: `server._select` / `server._latest` (`/api/evidence`) and
`scripts/build_report.latest`. UTC-stamped names (`test-results-<UTC>.json`) sort by time at rank 3.

## B2: `fuzz/console.py`

`utf8_console()` calls `stream.reconfigure(encoding='utf-8', errors='replace')` on stdout/stderr and sets
`PYTHONIOENCODING=utf-8` (setdefault) for children. Each entry point calls it inside
`if __name__ == '__main__':` so importing a module changes nothing. `scripts/e2e_check.py` now puts the
project root on `sys.path` so it can import the helper.

## Testing

`tests/test_evidence_select.py` copies the real evidence files to `tmp_path`, forces equal mtimes (and the
stale file newest), and checks `select` and `server.evidence_summary()` pick
`mutations-s2026-v300-a300-phaseA-r3.json` (100 %). A source scan asserts `getmtime` is gone from both
selectors. The old code was run against the same copy and picked the 82.4 % file (recorded in
`docs/TEST-REPORT.md`).
