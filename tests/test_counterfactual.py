"""
Counterfactual Replay tests (.kiro/specs/counterfactual-replay/).

Unit tests need no COBOL. The `live` tests run the real cobol/invoice.exe.
Nothing here writes to python/ or golden/.
"""
from __future__ import annotations

import os
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)

from fuzz.counterfactual import (SWITCH_FOR_RULE, cobol_reads_past_eof, decide, plan_variants,  # noqa: E402
                                 replay_cases)
from fuzz.explain import analyze  # noqa: E402
from fuzz.legacy_switches import ORDER, SWITCHES, build_shadow, canonical, key  # noqa: E402
from fuzz.oracle import CobolOracle, load_module, read_source, run_python, sha256_file  # noqa: E402
from fuzz.shadow_worker import run_variants  # noqa: E402

CX = os.path.join(ROOT, 'evidence', 'counterexamples')
TD = os.path.join(ROOT, 'cobol', 'testdata')
INVOICE_PY = os.path.join(ROOT, 'python', 'invoice.py')


def _recs(path):
    with open(path, encoding='ascii') as f:
        return [ln.rstrip('\r\n') for ln in f]


# ── switches (pure) ─────────────────────────────────────────────────────────

@pytest.mark.parametrize('sid', ORDER)
def test_each_switch_applies_exactly_once(sid):
    src = read_source()
    out, err = build_shadow(src, [sid])
    assert err is None and out != src
    for old, new in SWITCHES[sid]['patches']:
        assert src.count(old) == 1 and out.count(new) == 1


def test_all_switches_together_compile():
    out, err = build_shadow(read_source(), ORDER)
    assert err is None
    compile(out, '<shadow>', 'exec')


def test_every_switch_maps_to_register_rules():
    for sid, s in SWITCHES.items():
        assert s['rules'] and s['cobol'].startswith('invoice.cob:')
    for rule, sid in SWITCH_FOR_RULE.items():
        assert rule in SWITCHES[sid]['rules']
    assert not {'D1', 'D3', 'D9'} & set(SWITCH_FOR_RULE)  # fixed rules / no oracle: no switch


def test_unknown_switch_and_port_refused_before_any_process():
    with pytest.raises(ValueError):
        canonical(['EVAL_CODE'])
    with pytest.raises(ValueError):
        run_variants([{'id': 0, 'switches': ['nope'], 'records': []}])
    with pytest.raises(ValueError):
        run_variants([{'id': 0, 'switches': [], 'records': []}], port='import os')


def test_patch_target_missing_marks_shadow_invalid():
    out, err = build_shadow('def process(r):\n    return []\n', ['STALE_FOOTER'])
    assert out is None and 'found 0 times' in err


def test_plan_variants_contains_port_and_leave_one_out():
    v = plan_variants(('STALE_FOOTER',))
    assert v[0] == () and ('STALE_FOOTER',) in v and tuple(ORDER) in v
    assert all(tuple(x for x in ORDER if x != s) in v for s in ORDER)


def test_cobol_reading_model_d3():
    h = 'H000001ACME                          03' + '0000' + '0000'
    i = 'IWIDGET              0001' + '00000100'
    assert cobol_reads_past_eof([h, i]) is True            # 3 slots, 1 record left
    assert cobol_reads_past_eof([h, i, i, i]) is False
    h2 = h[:37] + '01' + h[39:]
    assert cobol_reads_past_eof([h, h2, i]) is True        # D2 merge then EOF


# ── decide (pure, synthetic results) ────────────────────────────────────────

def _res(port_lines, variants, rules=()):
    r = {'PORT': {'lines': port_lines, 'error': None},
         '_bases': {'detected': tuple(canonical({SWITCH_FOR_RULE[x] for x in rules})), 'all': tuple(ORDER),
                    'rules': list(rules)}}
    for sw, lines in variants.items():
        r[key(sw)] = {'lines': lines, 'error': None}
    return r


def test_decide_none_needed():
    assert decide({'lines': ['a'], 'error': None}, _res(['a'], {}))['proof'] == 'NONE_NEEDED'


def test_decide_not_reproduced_when_no_variant_matches():
    res = _res(['b'], {tuple(ORDER): ['c']} | {tuple(x for x in ORDER if x != s): ['c'] for s in ORDER})
    assert decide({'lines': ['a'], 'error': None}, res)['proof'] == 'NOT_REPRODUCED'


def test_decide_proven_minimal_set():
    full = tuple(ORDER)
    variants = {full: ['a'], ('STALE_FOOTER',): ['a']}
    for s in ORDER:
        loo = tuple(x for x in ORDER if x != s)
        variants[loo] = ['b'] if s == 'STALE_FOOTER' else ['a']
    d = decide({'lines': ['a'], 'error': None}, _res(['b'], variants))
    assert d['proof'] == 'PROVEN' and d['causal_switches'] == ['STALE_FOOTER'] and d['causal_rules'] == ['D5']


def test_decide_no_oracle_prefix():
    d = decide({'lines': None, 'error': 'exit 1', 'partial_lines': ['x']}, _res(['x', 'y'], {}))
    assert d['proof'] == 'NO_ORACLE' and d['partial_prefix_agrees'] is True


# ── isolated worker ─────────────────────────────────────────────────────────

def test_worker_port_matches_in_process_port_and_golden():
    mod = load_module()
    names = ['basic', 'edge', 'invalid', 'rounding']
    recs = {n: _recs(os.path.join(TD, f'input_{n}.dat')) for n in names}
    r = run_variants([{'id': n, 'switches': [], 'records': recs[n]} for n in names])
    for res in r['results']:
        n = res['id']
        assert res['lines'] == run_python(mod, recs[n])['lines']
        assert res['lines'] == _recs(os.path.join(ROOT, 'golden', f'output_{n}.txt'))
    assert r['port_sha256'] == sha256_file(INVOICE_PY).lower()


def test_worker_timeout_gives_errors_not_matches():
    r = run_variants([{'id': 0, 'switches': [], 'records': ['H']}], timeout=0.001)
    assert r.get('worker_error') and r['results'][0]['lines'] is None


def test_shadow_runs_do_not_change_project_files():
    before = sha256_file(INVOICE_PY)
    run_variants([{'id': 0, 'switches': list(ORDER), 'records': _recs(os.path.join(TD, 'input_basic.dat'))}])
    assert sha256_file(INVOICE_PY) == before


# ── live: real COBOL ────────────────────────────────────────────────────────

LIVE = [
    ('manual-d4-line-total-wraps.dat', 'canonical', 'PROVEN', ['PIC9_8V99_WRAP']),
    ('manual-d5-overflow-stale-footer.dat', 'canonical', 'PROVEN', ['STALE_FOOTER']),
    ('cx-count_more-s2026-i0-financial.dat', 'canonical', 'PROVEN', ['MERGE_ON_HEADER']),
    ('cx-wide_grand_total-s2026-i0-financial.dat', 'canonical', 'PROVEN', ['EDIT_7_DIGITS']),
    ('cx-junk_numeric-s2026-i19-financial.dat', 'canonical', 'PROVEN', ['NUMVAL_LENIENT']),
    ('cx-adversarial-s2026-i0-py_reject.dat', 'canonical', 'PROVEN', ['NUMVAL_LENIENT']),
    ('cx-truncated_eof-s2026-i0-cobol_fail.dat', 'canonical', 'NO_ORACLE', []),
    ('cx-junk_numeric-s2026-i8-cobol_fail.dat', 'canonical', 'PARTIAL_PROVEN', ['NUMVAL_LENIENT']),
    ('cx-leading_space_text-s2026-i0-text.dat', 'canonical', 'NONE_NEEDED', []),
    # A real port bug (M2: discount subtracted twice) inside a D5 case is NOT explained away.
    ('manual-d5-overflow-stale-footer.dat', 'M2', 'NOT_REPRODUCED', []),
    # M16 edits the line PIC9_8V99_WRAP patches: no switch set can be built, so no conclusion.
    ('manual-d4-line-total-wraps.dat', 'M16', 'SHADOW_INVALID', []),
]


@pytest.fixture(scope='module')
def oracle():
    with CobolOracle() as o:
        yield o


@pytest.mark.parametrize('fname,port,proof,causal', LIVE)
def test_live_counterfactual(oracle, fname, port, proof, causal):
    recs = _recs(os.path.join(CX, fname))
    cobol = oracle.run(recs)
    p = replay_cases([{'records': recs, 'cobol': cobol, 'rules': [h['rule'] for h in analyze(recs)]}], port=port)[0]
    assert p['proof'] == proof, p
    assert p['causal_switches'] == causal
    if proof in ('PROVEN', 'PARTIAL_PROVEN'):
        hit = [v for v in p['variants'] if v['key'] == key(causal)]
        assert hit and (hit[0]['matches_cobol'] or hit[0]['matches_cobol_partial'])
        assert hit[0]['shadow_sha256']
    if proof == 'NO_ORACLE':
        assert p['partial_prefix_agrees'] is True
