"""K7b static checks on ui/seance.html: verdict colours are not the only signal, session bar exists, borders visible."""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UI = open(os.path.join(ROOT, 'ui', 'seance.html'), encoding='utf-8').read()


def _lum(h):
    h = h.lstrip('#')
    v = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]


def _ratio(a, b):
    x, y = _lum(a), _lum(b)
    return (max(x, y) + 0.05) / (min(x, y) + 0.05)


def _tok(name):
    return re.search(r'--' + name + r'\s*:\s*(#[0-9a-fA-F]{6})', UI).group(1)


def test_every_verdict_has_icon_label_and_colour_class():
    for v in ('PORT_DEFECT', 'APPROVED_DIVERGENCE', 'UNRESOLVED', 'FAITHFUL'):
        assert f'.bc-card.played.v-{v}' in UI
        assert re.search(v + r": \['[^']+', '[A-Z]+'\]", UI), v


def test_session_release_bar_is_sticky_and_announced():
    assert 'id="bc-session"' in UI and 'position:sticky' in re.search(r'#bc-session \{[^}]*\}', UI).group(0)
    assert 'aria-live="polite"' in re.search(r'<div id="bc-session"[^>]*>', UI).group(0)


def test_session_verdicts_come_from_engine_result_only():
    assert re.search(r'bcSeen\(\)\[bc\.card\] = s\.verdict', UI)


def test_panel_borders_are_visible_and_muted_text_is_aa():
    assert _ratio(_tok('border'), _tok('panel')) >= 1.6
    assert _ratio(_tok('muted'), _tok('panel')) >= 4.5


def test_primary_action_states_what_runs():
    m = re.search(r'onclick="runSeance\(\)">([^<]*)', UI)
    assert 'legacy program and port' in m.group(1)
