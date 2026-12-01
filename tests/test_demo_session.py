"""scripts/demo_session.py: the seeded deck is a fixed permutation of the real deck (no fabricated cards)."""
import importlib.util
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _mod():
    spec = importlib.util.spec_from_file_location('demo_session', os.path.join(ROOT, 'scripts', 'demo_session.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_seeded_sheet_is_stable_and_a_permutation_of_the_deck():
    m = _mod()
    a, b = m.sheet(1202), m.sheet(1202)
    assert a == b
    from engine.challenge import card_table
    from engine.pairs import get_pair
    for pid in ('cobol-python', 'js-python'):
        ports = sorted(c['port'] for c in card_table(get_pair(pid)))
        assert sorted(a[pid].values()) == ports
    assert a['cobol-python']['card-15'] == 'M8' and a['js-python']['card-12'] == 'JM4'
