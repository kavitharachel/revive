"""Repair loop and independent reverification (spec: copilot-court-repair R3-R4).

Light tests only: operators, fault localisation, the independence of the reverifier, the recorded
runs, and the failure path of the reverification worker. The expensive runs live in
evidence/repair-loop-*.json (scripts/repair_all.py)."""
import ast
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from engine import loop, repair, repair_ops, reverify, sbfl  # noqa: E402

SRC = '''def process(records):
    out = []
    for r in records:
        if r == 'bad':
            out.append('x')
        else:
            out.append('y')
    return out
'''
STATUSES = {'REPAIRED_AWAITING_HUMAN_APPROVAL', 'NO_REPAIR_FOUND', 'REJECTED', 'HELD_FOR_REVIEW',
            'NOT_A_REGRESSION', 'ERROR'}


def _imports(path):
    tree = ast.parse(open(os.path.join(ROOT, path), encoding='utf-8').read())
    mods = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom):
            mods.add((n.module or '').split('.')[0])
            mods |= {(n.module or '') + '.' + a.name for a in n.names}
        elif isinstance(n, ast.Import):
            mods |= {a.name for a in n.names}
    return mods


# ── independence (R4.1): the reverifier must not see how the repair was made ──────────────
def test_reverifier_imports_nothing_from_the_repairer_or_the_catalogue():
    mods = _imports('engine/reverify.py')
    for banned in ('engine.repair', 'engine.sbfl', 'engine.repair_ops', 'engine.challenge', 'mutations', 'fuzz',
                   'engine.loop', 'engine.court'):
        assert not any(m == banned or m.startswith(banned + '.') for m in mods), banned
    assert 'repair' not in {m.split('.')[-1] for m in mods if m.startswith('engine.')}


def test_repair_operators_are_generic_standard_library_only():
    top = {m.split('.')[0] for m in _imports('engine/repair_ops.py')}
    assert top <= {'__future__', 'ast', 'io', 'tokenize'}, top


def test_repairer_never_sees_the_card_table_or_the_catalogue():
    mods = _imports('engine/repair.py') | _imports('engine/sbfl.py')
    assert not any(m.startswith(('mutations', 'fuzz', 'engine.challenge', 'engine.pairs')) for m in mods)


def test_reverifier_runs_in_isolated_interpreter_mode():
    text = open(os.path.join(ROOT, 'engine', 'reverify.py'), encoding='utf-8').read()
    assert "'-I'" in text and 'capture_output=True' in text


# ── operators ─────────────────────────────────────────────────────────────────
def test_every_candidate_is_a_single_line_edit_that_still_parses():
    cands = list(repair_ops.candidates(SRC, [4, 5]))
    assert cands
    base = SRC.splitlines()
    for c in cands:
        ast.parse(c['source'])
        new = c['source'].splitlines()
        changed = [i for i, (a, b) in enumerate(zip(base, new)) if a != b]
        assert len(changed) <= 1 and len(new) == len(base), c['op']
        assert c['source'] != SRC


def test_operators_include_the_expected_edits_and_are_deterministic():
    a = [(c['op'], c['line'], c['new']) for c in repair_ops.candidates(SRC, [4, 5])]
    b = [(c['op'], c['line'], c['new']) for c in repair_ops.candidates(SRC, [4, 5])]
    assert a == b
    assert ('CMP_SWAP', 4, '!=') in a
    assert any(op == 'DELETE_STMT' and ln == 5 for op, ln, _ in a)


def test_non_parsing_source_gives_no_candidates():
    assert list(repair_ops.candidates('def process(:', [1])) == []


# ── fault localisation ────────────────────────────────────────────────────────
def test_ochiai_ranks_the_line_only_the_failing_input_runs_first():
    rank = sbfl.ochiai(SRC, [['bad']], [['ok'], ['fine']])
    assert rank[0]['line'] == 5 and rank[0]['score'] == 1.0
    shared = next(r for r in rank if r['line'] == 3)
    assert shared['score'] < rank[0]['score']
    assert rank[0]['text'] == "out.append('x')"


def test_ochiai_has_no_suspects_without_failing_inputs():
    assert sbfl.ochiai(SRC, [], [['ok']]) == []


def test_predicate_expansion_adds_the_guarding_condition():
    out = repair.with_predicates(SRC, [5])
    assert out[0] == 5 and 4 in out


# ── reverification worker: a bad candidate is REJECTED, never raises ──────────
def test_uncompilable_candidate_is_rejected_by_the_worker():
    r = reverify.reverify('js-python', 'def process(:', seed=7, time_limit=1.0, timeout=120)
    assert r['status'] == 'REJECTED'
    assert r['clauses']['e_interface']['pass'] is False
    assert len(r['sealed_sha256']) == 64


def test_candidate_without_process_is_rejected():
    r = reverify.reverify('js-python', 'x = 1\n', seed=7, time_limit=1.0, timeout=120)
    assert r['status'] == 'REJECTED' and r['clauses']['e_interface']['pass'] is False


def test_worker_failure_is_a_rejected_result_not_an_exception():
    r = reverify.reverify('no-such-pair', SRC, seed=1, time_limit=1.0, timeout=120)
    assert r['status'] == 'REJECTED' and 'worker' in r['clauses']


# ── recorded runs (evidence/repair-loop-*.json) ───────────────────────────────
@pytest.fixture(scope='module')
def recorded():
    return loop.recorded_repairs()


def test_both_pairs_have_a_complete_recorded_run(recorded):
    assert {r['pair'] for r in recorded} == {'cobol-python', 'js-python'}
    for r in recorded:
        assert r['complete'] is True and len(r['results']) == r['cards_expected']


def test_tally_equals_the_card_results_and_failures_are_published(recorded):
    for r in recorded:
        counts = {}
        for x in r['results']:
            assert x['status'] in STATUSES, x['status']
            counts[x['status']] = counts.get(x['status'], 0) + 1
        for k, v in counts.items():
            assert r['tally'][k] == v, (r['pair'], k)
        assert r['tally'].get('NO_REPAIR_FOUND', 0) >= 1        # not every card is repairable; stated, not hidden
        repaired = r['tally'].get('REPAIRED_AWAITING_HUMAN_APPROVAL', 0)
        assert r['tally']['exact_restore'] + r['tally']['alternative_repair'] == repaired


def test_recorded_runs_never_reveal_the_port_or_release_anything(recorded):
    blob = json.dumps(recorded)
    assert '"card_port"' not in blob
    for r in recorded:
        assert 'human decision' in r['rule'] or 'human' in r['rule']
        for x in r['results']:
            assert 'port' not in (x.get('reveal') or {})
            assert x.get('human_approval_required', True) is True
            assert x['status'] != 'RELEASED'


def test_accepted_repairs_passed_every_reverification_clause():
    for pid in ('cobol-python', 'js-python'):
        import glob
        files = sorted(glob.glob(os.path.join(ROOT, 'evidence', f'repair-loop-{pid}-*.json')))
        doc = json.load(open(files[-1], encoding='utf-8'))
        for res in doc['results']:
            if res['status'] != 'REPAIRED_AWAITING_HUMAN_APPROVAL':
                continue
            acc = [c for c in res['candidates'] if c.get('decision') == 'ACCEPTED_FOR_HUMAN_REVIEW']
            assert len(acc) == 1
            cl = acc[0]['reverification']['clauses']
            assert all(cl[k]['pass'] for k in ('a_golden', 'b_blind_search', 'd_corrections_preserved', 'e_interface'))
            assert acc[0]['c_counterexample_after_seal']['pass'] is True
            assert acc[0]['reverification']['seed'] != 2026       # held-out seed, not the discovery seed


def test_declared_correction_inputs_exist_for_both_pairs():
    for pid in ('cobol-python', 'js-python'):
        ins = loop.correction_inputs(pid)
        assert ins and all(isinstance(r, list) and r for r in ins)


def test_public_result_strips_port_identity():
    out = loop.public_result({'status': 'X', 'card_port': 'M8', 'reveal': {'port': 'M8', 'exact_restore': True}}, 3)
    assert 'card_port' not in out and 'port' not in out['reveal'] and out['card_no'] == 3


def test_code_line_comparison_ignores_import_lines():
    assert loop.code_lines_equal('import os\nx = 1\n', 'x = 1\n')
    assert not loop.code_lines_equal('x = 1\n', 'x = 2\n')


def test_the_repository_is_never_written_by_the_loop():
    text = open(os.path.join(ROOT, 'engine', 'loop.py'), encoding='utf-8').read()
    assert 'tempfile.mkdtemp' in text and 'shutil.rmtree' in text
    assert "open(os.path.join(ROOT" not in text.replace("open(os.path.join(ROOT, RECORDED[pair_id])", '')
