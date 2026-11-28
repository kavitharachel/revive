"""
Counterfactual Replay: prove which approved COBOL behaviour CAUSED a difference.

Spec: .kiro/specs/counterfactual-replay/ (requirements 3.1-3.6).

For one case we already have the real COBOL result. We then run the port and
legacy shadows (fuzz/legacy_switches.py) in the isolated worker and compare
each against COBOL byte for byte:

  NONE_NEEDED     port == COBOL
  PROVEN          a shadow built from approved switches == COBOL; `causal` is
                  the minimal set found by leave-one-out (each one necessary)
  REFUSAL_ONLY    port refused the input (D7/D8) and no shadow reproduced COBOL
  NOT_REPRODUCED  outputs differ and no switch set reproduces COBOL
  SHADOW_INVALID  a switch could not be applied to this port (a mutant changed its
                  patch target), so "not reproduced" cannot be established
  NO_ORACLE       COBOL produced no complete report (e.g. D3, status 46)
  PARTIAL_NOT_REPRODUCED  no complete report; the lines COBOL did write differ
                  from the port and no switch set reproduces them
  PARTIAL_PROVEN  no complete report, but a shadow reproduces every line COBOL
                  wrote before it stopped (prefix match); proves the visible part

Nothing here can mark a case PROVEN without an exact line-for-line match with
a COBOL output produced by a real run.
"""
from __future__ import annotations

from fuzz.legacy_switches import ORDER, SWITCHES, canonical, key
from fuzz.shadow_worker import run_variants

SWITCH_FOR_RULE = {'D2': 'MERGE_ON_HEADER', 'D4': 'PIC9_8V99_WRAP', 'D4b': 'EDIT_7_DIGITS',
                   'D5': 'STALE_FOOTER', 'D6': 'EDIT_7_DIGITS', 'D7': 'NUMVAL_LENIENT',
                   'D8': 'NUMVAL_LENIENT'}
REJECT_PREFIX = 'RecordFormatError:'
BATCH = 50


def cobol_reads_past_eof(records: list[str]) -> bool:
    """True when COBOL's own reading model hits end of file inside an item block (D3).

    fuzz/explain.py follows the port's reading (it stops a block at the next
    header), so it misses D3 when COBOL first merges a header (D2) and then runs
    out of records. Model of invoice.cob 0000-MAIN / 2000-PROCESS-INVOICE:
    a valid header consumes WS-ITEM-COUNT records of ANY type; reaching EOF
    inside that loop is followed by another READ (line 149) -> status 46.
    Header validity is approximated (blank customer, discount > 100%).
    """
    i, n = 0, len(records)
    while i < n:
        rec = records[i]
        if not rec.startswith('H'):
            i += 1
            continue
        raw_count, raw_disc = rec[37:39].strip(), rec[39:43].strip()
        count = int(raw_count) if raw_count.isdigit() else 0
        valid = bool(rec[7:37].strip()) and not (raw_disc.isdigit() and int(raw_disc) > 10000)
        if not valid:
            i += 1
            continue
        if count > n - (i + 1):  # fewer records left than declared slots
            return True
        i += 1 + count
    return False


def detected_switches(rule_ids) -> tuple[str, ...]:
    return canonical({SWITCH_FOR_RULE[r] for r in rule_ids if r in SWITCH_FOR_RULE})


def plan_variants(det: tuple[str, ...]) -> list[tuple[str, ...]]:
    """Variants to run in the first batch: port, detected set, all, and leave-one-out of both."""
    full = tuple(ORDER)
    out: list[tuple[str, ...]] = [()]
    for base in (det, full):
        if base and base not in out:
            out.append(base)
        for s in base:
            v = tuple(x for x in base if x != s)
            if v not in out:
                out.append(v)
    return out


def _same(a, b) -> bool:
    return a is not None and b is not None and list(a) == list(b)


def _rules_of(switches, detected_rules) -> list[str]:
    """Rules of the causal switches; narrowed to the rules seen in the input when they overlap
    (NUMVAL_LENIENT covers D7 and D8, EDIT_7_DIGITS covers D4b and D6)."""
    rules = {r for s in switches for r in SWITCHES[s]['rules']}
    seen = rules & set(detected_rules or [])
    return sorted(seen or rules)


def _prefix(lines, partial) -> bool:
    return lines is not None and partial is not None and list(lines[:len(partial)]) == list(partial)


def _minimal(base, res, ok):
    """Leave-one-out: switches whose removal breaks the match."""
    need = []
    for s in base:
        v = key(tuple(x for x in base if x != s))
        if not ok(res.get(v, {}).get('lines')):
            need.append(s)
    return tuple(need)


def _search(res, ok, out, proof_name):
    """Find the first base (detected, then all) whose shadow satisfies ok(); minimise it."""
    for base_name in ('detected', 'all'):
        base = res.get('_bases', {}).get(base_name)
        if not base or not ok(res.get(key(base), {}).get('lines')):
            continue
        need = _minimal(base, res, ok)
        if need and need != base and key(need) not in res:
            out.update(proof='RETRY', retry=need, base=base, reproduced_by=base_name, final=proof_name)
            return out
        causal = need if need and ok(res.get(key(need), {}).get('lines')) else base
        out.update(proof=proof_name, reproduced_by=base_name, causal_switches=list(causal),
                   causal_rules=_rules_of(causal, res.get('_bases', {}).get('rules')))
        return out
    return None


def decide(cobol_res: dict, res: dict) -> dict:
    """res: {variant key: {'lines', 'error'}, '_bases': {...}}. Returns the proof dict (may ask for a retry).

    With no complete COBOL report, the lines COBOL wrote before stopping
    (partial_lines) are the only oracle: a shadow is credited if its output
    STARTS WITH exactly those lines (PARTIAL_PROVEN). That proves the cause of
    the visible part only; the rest has no oracle.
    """
    port = res.get('PORT', {})
    out = {'port_error': port.get('error'), 'causal_switches': [], 'causal_rules': []}
    if cobol_res.get('error') or cobol_res.get('lines') is None:
        partial = cobol_res.get('partial_lines')
        pl = port.get('lines')
        out.update(proof='NO_ORACLE', partial_lines=len(partial) if partial is not None else None,
                   partial_prefix_agrees=None if partial is None or pl is None else _prefix(pl, partial))
        if partial and out['partial_prefix_agrees'] is not True:  # differs, or the port refused
            found = _search(res, lambda ln: _prefix(ln, partial), out, 'PARTIAL_PROVEN')
            if found:
                return found
            if out['partial_prefix_agrees'] is False:
                out['proof'] = 'SHADOW_INVALID' if _all_invalid(res) else 'PARTIAL_NOT_REPRODUCED'
        return out
    c = cobol_res['lines']
    if _same(port.get('lines'), c):
        out.update(proof='NONE_NEEDED')
        return out
    found = _search(res, lambda ln: _same(ln, c), out, 'PROVEN')
    if found:
        return found
    if _all_invalid(res):
        out.update(proof='SHADOW_INVALID')
    else:
        out.update(proof='REFUSAL_ONLY' if (port.get('error') or '').startswith(REJECT_PREFIX) else 'NOT_REPRODUCED')
    return out


def _all_invalid(res) -> bool:
    """True when the all-switches shadow could not be built for this port (a mutant changed a
    patch target). Then 'nothing reproduces COBOL' is not established, so no defect is claimed."""
    full = res.get('_bases', {}).get('all')
    err = res.get(key(full), {}).get('error') if full else None
    return bool(err and err.startswith('SHADOW_INVALID'))


def replay_cases(cases: list[dict], port: str = 'canonical', timeout: int = 120) -> list[dict]:
    """cases: [{'records', 'cobol': cobol_res, 'rules': [rule ids]}] -> proof dict per case.

    Each proof dict also carries 'variants' (key -> matches_cobol / sha256 / error),
    'port_lines' and 'port_sha256' (the port under test, run in the same worker).
    """
    proofs: list[dict | None] = [None] * len(cases)
    for start in range(0, len(cases), BATCH):
        chunk = list(range(start, min(start + BATCH, len(cases))))
        jobs, bases = [], {}
        for ci in chunk:
            det = detected_switches(cases[ci].get('rules') or [])
            bases[ci] = {'detected': det, 'all': tuple(ORDER), 'rules': cases[ci].get('rules') or []}
            for v in plan_variants(det):
                jobs.append({'id': f'{ci}|{key(v)}', 'switches': list(v), 'records': cases[ci]['records']})
        resp = run_variants(jobs, port=port, timeout=timeout)
        per = {ci: {'_bases': bases[ci]} for ci in chunk}
        for r in resp['results']:
            ci, k = r['id'].split('|', 1)
            per[int(ci)][k] = r
        retry_jobs = []
        for ci in chunk:
            d = decide(cases[ci]['cobol'], per[ci])
            if d['proof'] == 'RETRY':
                retry_jobs.append({'id': f'{ci}|{key(d["retry"])}', 'switches': list(d['retry']),
                                   'records': cases[ci]['records']})
        if retry_jobs:
            resp2 = run_variants(retry_jobs, port=port, timeout=timeout)
            for r in resp2['results']:
                ci, k = r['id'].split('|', 1)
                per[int(ci)][k] = r
            resp['shadows'].update(resp2.get('shadows', {}))
        for ci in chunk:
            d = decide(cases[ci]['cobol'], per[ci])
            if d['proof'] == 'RETRY':  # should not happen after the retry batch
                d = {**d, 'proof': d['final'], 'causal_switches': list(d['base']),
                     'causal_rules': _rules_of(d['base'], bases[ci]['rules'])}
            c_lines = cases[ci]['cobol'].get('lines')
            d['variants'] = [
                {'key': k, 'switches': list(canonical(v.get('switches') or ([] if k == 'PORT' else k.split('+')))),
                 'matches_cobol': _same(v.get('lines'), c_lines),
                 'matches_cobol_partial': (_prefix(v.get('lines'), cases[ci]['cobol'].get('partial_lines'))
                                           if c_lines is None and cases[ci]['cobol'].get('partial_lines') else None),
                 'error': v.get('error'),
                 'shadow_sha256': (resp['shadows'].get(k) or {}).get('sha256')}
                for k, v in per[ci].items() if not k.startswith('_')]
            d['detected_switches'] = list(bases[ci]['detected'])
            d['port_lines'] = per[ci].get('PORT', {}).get('lines')
            d['port_sha256'] = resp.get('port_sha256')
            if resp.get('worker_error'):
                d['worker_error'] = resp['worker_error']
            proofs[ci] = d
    return proofs  # type: ignore[return-value]
