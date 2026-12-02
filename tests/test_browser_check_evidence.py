"""The recorded real-browser run (scripts/browser_check.py, evidence/browser-check-*.json) must exist, pass, and cover the
areas the final gate names. The browser itself is not started by the test suite (it needs Edge and a running server)."""
import glob
import json
import os

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = sorted(glob.glob(os.path.join(ROOT, 'evidence', 'browser-check-2*.json')))
pytestmark = pytest.mark.skipif(not FILES, reason='browser check not run yet')


@pytest.fixture(scope='module')
def doc():
    return json.load(open(FILES[-1], encoding='utf-8'))


def test_latest_run_passed_everything_and_is_marked_observed(doc):
    assert doc['observed'] is True and doc['all_passed'] is True and doc['passed'] == doc['total'] >= 30
    assert doc['live_played'] is True and 'real clicks' in doc['browser']


@pytest.mark.parametrize('area', ['desktop:', 'mobile 360:', 'keyboard:', 'copilot:', 'deep link:', 'loading state:', 'error state:',
                                  'assurance', 'repair tab', 'live:', 'no uncaught JavaScript'])
def test_every_required_area_has_a_passing_check(doc, area):
    hits = [c for c in doc['checks'] if area in c['name']]
    assert hits and all(c['pass'] for c in hits), area


def test_screenshots_exist_for_desktop_and_mobile(doc):
    names = [os.path.basename(s) for s in doc['screenshots']]
    assert any(n.startswith('final-desktop') for n in names) and any(n.startswith('final-mobile') for n in names)
    for s in doc['screenshots']:
        assert os.path.getsize(os.path.join(ROOT, s)) > 5000


def test_limits_are_stated(doc):
    assert any('physical phone' in x for x in doc['not_covered'])
