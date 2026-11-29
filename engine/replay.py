"""
Counterfactual replay, language-independent (moved from fuzz/counterfactual.py; logic unchanged).

For one case we have the real LEGACY result (`source`). The port and its legacy shadows (each
re-creating some legacy behaviours via a SwitchSet) run in an isolated worker; each output is
compared with the legacy output byte for byte:

  NONE_NEEDED     port == legacy
  PROVEN          a shadow built from declared switches == legacy; causal set minimal (leave-one-out)
  REFUSAL_ONLY    port refused the input and no shadow reproduced the legacy output
  NOT_REPRODUCED  outputs differ and no switch set reproduces the legacy output
  SHADOW_INVALID  a switch could not be applied to this port (patch target changed)
  NO_ORACLE       the legacy program produced no complete output
  PARTIAL_NOT_REPRODUCED / PARTIAL_PROVEN  the legacy program stopped early; only the lines it
                  wrote are an oracle (prefix match)

Nothing here can mark a case PROVEN without an exact line-for-line match with a legacy output
produced by a real run.
"""
from __future__ import annotations

from engine.switchset import SwitchSet

REJECT_PREFIX = 'RecordFormatError:'
BATCH = 50


def detected_switches(ss: SwitchSet, rule_ids) -> tuple[str, ...]:
    m = ss.switch_for_rule()
    return ss.canonical({m[r] for r in rule_ids if r in m})


def plan_variants(ss: SwitchSet, det: tuple[str, ...]) -> list[tuple[str, ...]]:
    """Variants to run in the first batch: port, detected set, all, and leave-one-out of both."""
    full = tuple(ss.order)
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


def _prefix(lines, partial) -> bool:
    return lines is not None and partial is not None and list(lines[:len(partial)]) == list(partial)


def _minimal(ss, base, res, ok):
    need = []
    for s in base:
        v = ss.key(tuple(x for x in base if x != s))
        if not ok(res.get(v, {}).get('lines')):
            need.append(s)
    return tuple(need)


def _search(ss, res, ok, out, proof_name):
    for base_name in ('detected', 'all'):
        base = res.get('_bases', {}).get(base_name)
        if not base or not ok(res.get(ss.key(base), {}).get('lines')):
            continue
        need = _minimal(ss, base, res, ok)
        if need and need != base and ss.key(need) not in res:
            out.update(proof='RETRY', retry=need, base=base, reproduced_by=base_name, final=proof_name)
            return out
        causal = need if need and ok(res.get(ss.key(need), {}).get('lines')) else base
        out.update(proof=proof_name, reproduced_by=base_name, causal_switches=list(causal),
                   causal_rules=ss.rules_of(causal, res.get('_bases', {}).get('rules')))
        return out
    return None


def _all_invalid(ss, res) -> bool:
    full = res.get('_bases', {}).get('all')
    err = res.get(ss.key(full), {}).get('error') if full else None
    return bool(err and err.startswith('SHADOW_INVALID'))


def decide(ss: SwitchSet, source_res: dict, res: dict) -> dict:
    port = res.get('PORT', {})
    out = {'port_error': port.get('error'), 'causal_switches': [], 'causal_rules': []}
    if source_res.get('error') or source_res.get('lines') is None:
        partial = source_res.get('partial_lines')
        pl = port.get('lines')
        out.update(proof='NO_ORACLE', partial_lines=len(partial) if partial is not None else None,
                   partial_prefix_agrees=None if partial is None or pl is None else _prefix(pl, partial))
        if partial and out['partial_prefix_agrees'] is not True:
            found = _search(ss, res, lambda ln: _prefix(ln, partial), out, 'PARTIAL_PROVEN')
            if found:
                return found
            if out['partial_prefix_agrees'] is False:
                out['proof'] = 'SHADOW_INVALID' if _all_invalid(ss, res) else 'PARTIAL_NOT_REPRODUCED'
        return out
    c = source_res['lines']
    if _same(port.get('lines'), c):
        out.update(proof='NONE_NEEDED')
        return out
    found = _search(ss, res, lambda ln: _same(ln, c), out, 'PROVEN')
    if found:
        return found
    if _all_invalid(ss, res):
        out.update(proof='SHADOW_INVALID')
    else:
        out.update(proof='REFUSAL_ONLY' if (port.get('error') or '').startswith(REJECT_PREFIX) else 'NOT_REPRODUCED')
    return out


def replay_cases(ss: SwitchSet, run_variants, cases: list[dict], port: str = 'canonical',
                 timeout: int = 120) -> list[dict]:
    """cases: [{'records', 'cobol': legacy_res, 'rules': [rule ids]}] -> proof dict per case.
    `run_variants(jobs, port=, timeout=)` runs shadows in an isolated process (engine/shadow_worker.py)."""
    proofs: list = [None] * len(cases)
    for start in range(0, len(cases), BATCH):
        chunk = list(range(start, min(start + BATCH, len(cases))))
        jobs, bases = [], {}
        for ci in chunk:
            det = detected_switches(ss, cases[ci].get('rules') or [])
            bases[ci] = {'detected': det, 'all': tuple(ss.order), 'rules': cases[ci].get('rules') or []}
            for v in plan_variants(ss, det):
                jobs.append({'id': f'{ci}|{ss.key(v)}', 'switches': list(v), 'records': cases[ci]['records']})
        resp = run_variants(jobs, port=port, timeout=timeout)
        per = {ci: {'_bases': bases[ci]} for ci in chunk}
        for r in resp['results']:
            ci, k = r['id'].split('|', 1)
            per[int(ci)][k] = r
        retry_jobs = []
        for ci in chunk:
            d = decide(ss, cases[ci]['cobol'], per[ci])
            if d['proof'] == 'RETRY':
                retry_jobs.append({'id': f'{ci}|{ss.key(d["retry"])}', 'switches': list(d['retry']),
                                   'records': cases[ci]['records']})
        if retry_jobs:
            resp2 = run_variants(retry_jobs, port=port, timeout=timeout)
            for r in resp2['results']:
                ci, k = r['id'].split('|', 1)
                per[int(ci)][k] = r
            resp['shadows'].update(resp2.get('shadows', {}))
        for ci in chunk:
            d = decide(ss, cases[ci]['cobol'], per[ci])
            if d['proof'] == 'RETRY':
                d = {**d, 'proof': d['final'], 'causal_switches': list(d['base']),
                     'causal_rules': ss.rules_of(d['base'], bases[ci]['rules'])}
            c_lines = cases[ci]['cobol'].get('lines')
            d['variants'] = [
                {'key': k, 'switches': list(ss.canonical(v.get('switches') or ([] if k == 'PORT' else k.split('+')))),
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
    return proofs
