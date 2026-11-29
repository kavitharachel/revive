"""Language-independent engine and the js-python pair (spec: .kiro/specs/universal-engine/)."""
import ast
import inspect
import os
import shutil
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)

from engine import challenge as ech  # noqa: E402
from engine import discover as edisc  # noqa: E402
from engine.mining import mine_comparisons  # noqa: E402
from engine.pairs import get_pair, pair_ids  # noqa: E402

HAS_NODE = shutil.which('node') is not None
needs_node = pytest.mark.skipif(not HAS_NODE, reason='Node.js not installed')


# ── blindness of the shared discovery engine ──────────────────────────────────
def test_engine_discovery_uses_only_generic_pair_services():
    """engine/discover.py may use the pair's oracle, schedule, detector, ledger, comparer and
    simplifiers - never its mutants, port sources, cards, case-file builder or runner factory."""
    tree = ast.parse(inspect.getsource(edisc))
    used = {n.attr for n in ast.walk(tree)
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == 'pair'}
    assert used <= {'ledger', 'oracle', 'schedule', 'golden', 'rules_of', 'classify', 'simplifiers'}, used
    imported = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert not {m for m in imported if m and ('pairs' in m or 'mutation' in m or 'challenge' in m
                                              or 'casefile' in m or 'shadow' in m)}
    assert list(inspect.signature(edisc.discover).parameters)[:2] == ['run_port', 'pair']


def test_registry_lists_only_real_pairs():
    assert pair_ids() == ['cobol-python', 'js-python']
    with pytest.raises(ValueError):
        get_pair('vba-python')        # not implemented: never claimed


# ── js-python pair definition ─────────────────────────────────────────────────
def test_js_ledger_switches_mutants_and_cards():
    p = get_pair('js-python')
    led = p.ledger()                                   # validated by engine/ledger.py
    assert set(led['by_rule']) == {f'J{i}' for i in range(1, 8)}
    src = p.origin_source()
    out, err = p.switches.build_shadow(src, p.switches.order)
    assert err is None and compile(out, 'x', 'exec')
    for m in p.mutants:
        assert p.port_source(m['id']) != src
    assert [m['id'] for m in p.mutants if m['equivalent']] == ['JM10']
    assert 'PARSE_LENIENT' not in p.fix_base('FIX-FLOAT_MONEY')     # refusal always kept
    cards = ech.card_table(p)
    assert len(cards) == 12 + 1 + 3
    assert {c['expected'] for c in cards if c['kind'] == 'approved'} == {'APPROVED_DIVERGENCE'}


def test_thresholds_are_mined_from_the_legacy_javascript():
    with open(os.path.join(ROOT, 'pairs', 'js_pricing', 'legacy', 'pricing.js'), encoding='utf-8') as f:
        th = {(str(t['value']), t['op']): t for t in mine_comparisons(f.read())}
    assert ('50', '>=') in th and 'subtotal' in th[('50', '>=')]['expr']
    assert ('30', '>') in th and 'coupon' in th[('30', '>')]['expr']


# ── real execution ────────────────────────────────────────────────────────────
@needs_node
def test_node_runner_is_sandboxed():
    from engine.node_oracle import NodeOracle
    fx = os.path.join(ROOT, 'tests', 'fixtures', 'js_escape.js')
    with NodeOracle(fx, 'escape') as o:
        r = o.run(['x'])
    assert r['lines'] is None and 'ReferenceError' in r['error']      # no require/process in the context
    with pytest.raises(ValueError):
        NodeOracle(os.path.join(os.path.dirname(ROOT), 'outside.js'), 'f')


@needs_node
def test_js_goldens_and_switch_fidelity_against_real_node():
    from pairs.js_pricing.adapter import SCENARIOS, random_case
    p = get_pair('js-python')
    can, emu = p.run_port('canonical'), p.run_port('FIX-PARSE_LENIENT')
    with p.oracle() as o:
        for s in SCENARIOS:
            assert o.run(p.golden_input(s))['lines'] == p.golden(s)      # goldens reproduce
            assert can(p.golden_input(s))['lines'] == p.golden(s)        # shipped port passes them
        for i in range(40):                                              # every legacy switch on:
            recs = random_case(424242, i)                                # byte-exact with Node
            assert emu(recs)['lines'] == o.run(recs)['lines']


@needs_node
def test_js_case_file_verdicts():
    p = get_pair('js-python')
    lex = ['O,1,A,0,0', 'L,X,1,9.50', 'L,Y,1,10.25']                      # J2 only
    cf = p.build_case_file(lex, 'canonical')
    assert cf['verdict'] == 'APPROVED_DIVERGENCE' and cf['counterfactual']['causal_rules'] == ['J2']
    assert p.build_case_file(['O,1,A,0,0', 'L,X,1,50.00'], 'JM1')['verdict'] == 'PORT_DEFECT'
    assert p.build_case_file(['O,1,A,0,0', 'L,X,1,5.00'], 'canonical')['verdict'] == 'FAITHFUL'
    orphan = p.build_case_file(['L,X,1,5.00'], 'canonical')               # legacy TypeError: no oracle
    assert orphan['verdict'] == 'APPROVED_DIVERGENCE' and orphan['counterfactual']['proof'] == 'NO_ORACLE'


def test_server_pairs_and_source_view_are_restricted():
    import server as srv
    ps = {p['id']: p for p in srv.pairs_summary()}
    assert set(ps) == {'cobol-python', 'js-python'} and ps['cobol-python']['cards'] == 27 and ps['js-python']['cards'] == 16
    body, err = srv.pair_source('js-python', 'legacy')
    assert err is None and 'function priceOrders' in body['text']
    for bad in (('js-python', '../server.py'), ('nope', 'legacy'), ('js-python', 'ledger')):
        assert srv.pair_source(*bad) == (None, 'unknown pair or file')



def test_recorded_results_only_for_runs_of_the_current_code(tmp_path):
    """The pair selector shows measured results only from a complete run whose fingerprint equals
    the code as it is now; a run of other code, or an incomplete one, is never shown."""
    import json
    import server
    real = server.recorded_results('js-python')
    if real is None:
        pytest.skip('no recorded js-python run for this exact code in this checkout')
    assert real['regressions'] == real['caught'] + real['missed'] + real['held']
    assert real['approved_total'] == 4
    d = json.load(open(os.path.join(server.ROOT, real['file']), encoding='utf-8'))
    (tmp_path / 'challenge-results-js-python-29990101T000000Z.json').write_text(
        json.dumps(dict(d, fingerprint_sha256='0' * 64)), encoding='utf-8')
    (tmp_path / 'challenge-results-js-python-29990101T000001Z.json').write_text(
        json.dumps(dict(d, complete=False)), encoding='utf-8')
    assert server.recorded_results('js-python', str(tmp_path)) is None
    (tmp_path / 'challenge-results-js-python-20000101T000000Z.json').write_text(json.dumps(d), encoding='utf-8')
    got = server.recorded_results('js-python', str(tmp_path))
    assert got and got['caught'] == real['caught'] and got['false_alarms'] == real['false_alarms']
