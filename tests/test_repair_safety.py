"""Repair safety (2026-12-03): a repair that passes reverification can still be wrong.

JS repair card 7 (evidence/repair-loop-js-python-20261202T075827Z.json) passed independent
reverification, but the independent audit found it caps orders at ten lines. These tests check that
such a proposal is classed UNSAFE_PROPOSAL, that nothing is ever releasable or auto-approvable, and
that recorded evidence is gated when it is read (the evidence file itself is never rewritten).
No legacy program is run here: the audit compares a candidate with the shipped Python release.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from engine import loop  # noqa: E402
from engine.pairs import get_pair  # noqa: E402

CARD7_CX = ['O,0,C,1,1', 'L,S,1,50']   # the recorded JS counterexample shape (one order, one line)

# A candidate that behaves like the card 7 proposal: identical to the shipped port, except that every
# order keeps only its first ten line records.
CAP_AT_TEN = '''

_shipped_process = process


def process(records):
    kept, n = [], 0
    for r in records:
        if str(r)[:1] == 'L':
            n += 1
            if n > 10:
                continue
        else:
            n = 0
        kept.append(r)
    return _shipped_process(kept)
'''


def test_audit_inputs_exceed_ten_lines():
    inputs = loop.audit_inputs([CARD7_CX])
    assert inputs, 'no audit input built'
    for recs in inputs:
        assert recs[0] == CARD7_CX[0]
        assert len(recs) - 1 > 10
        assert all(r[:1] == 'L' for r in recs[1:])


def test_shipped_release_is_equal_to_itself_on_long_orders():
    pair = get_pair('js-python')
    au = loop.behaviour_audit(pair, pair.port_source('canonical'), loop.audit_inputs([CARD7_CX]))
    assert au['inputs'] >= 3 and au['differences'] == 0


def test_ten_line_cap_is_detected_as_unsafe():
    pair = get_pair('js-python')
    capped = pair.port_source('canonical') + CAP_AT_TEN
    au = loop.behaviour_audit(pair, capped, loop.audit_inputs([CARD7_CX]))
    assert au['differences'] > 0, 'an order with more than ten lines must expose the cap'
    gate = loop.release_gate({'status': 'REPAIRED_AWAITING_HUMAN_APPROVAL',
                              'reveal': {'exact_restore': False, 'alternative_repair': True},
                              'behaviour_audit': au})
    assert gate['safety'] == 'UNSAFE_PROPOSAL'
    assert gate['releasable'] is False and gate['auto_approvable'] is False


def test_gate_classes_and_never_releasable():
    ok = {'status': 'REPAIRED_AWAITING_HUMAN_APPROVAL'}
    cases = [
        ({**ok, 'reveal': {'exact_restore': True}}, 'RESTORES_KNOWN_BEHAVIOUR'),
        ({**ok, 'reveal': {'exact_restore': False}, 'behaviour_audit': {'differences': 0}}, 'PROBE_EQUIVALENT'),
        ({**ok, 'reveal': {'exact_restore': False}}, 'UNAUDITED_ALTERNATIVE'),
        ({'status': 'UNSAFE_PROPOSAL'}, 'UNSAFE_PROPOSAL'),
        ({'status': 'NO_REPAIR_FOUND'}, 'NO_PROPOSAL'),
    ]
    for r, want in cases:
        g = loop.release_gate(r)
        assert g['safety'] == want, (r, g)
        assert g['releasable'] is False and g['auto_approvable'] is False and g['human_review_required'] is True


def test_recorded_alternative_repairs_are_never_shown_as_safe():
    for run in loop.recorded_repairs():
        for x in run['results']:
            g = x['release_gate']
            assert g['releasable'] is False and g['auto_approvable'] is False
            if (x.get('reveal') or {}).get('alternative_repair'):
                assert g['safety'] in ('UNSAFE_PROPOSAL', 'UNAUDITED_ALTERNATIVE', 'PROBE_EQUIVALENT')
                assert g['safety'] != 'RESTORES_KNOWN_BEHAVIOUR'
