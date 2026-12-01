"""The static REPLAY site is built only from recorded evidence (scripts/build_site.py)."""
import importlib.util
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _builder():
    spec = importlib.util.spec_from_file_location('build_site', os.path.join(ROOT, 'scripts', 'build_site.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _data(outs):
    js = outs['data/revive-data.js'].decode('utf-8')
    return json.loads(js.split('window.REVIVE_DATA = ', 1)[1].rstrip().rstrip(';'))


def test_committed_site_is_up_to_date_with_evidence():
    b = _builder()
    for path, content in b.build_outputs().items():
        with open(os.path.join(ROOT, 'site', path), 'rb') as f:
            assert f.read() == content, f'site/{path} is stale: run python scripts/build_site.py'


def test_build_is_deterministic():
    b = _builder()
    assert b.build_outputs() == b.build_outputs()


def test_site_data_equals_the_recorded_evidence_files():
    b = _builder()
    d = _data(b.build_outputs())
    for pid, path in b.RESULTS.items():
        with open(os.path.join(ROOT, path), encoding='utf-8') as f:
            assert d['pairs'][pid] == json.load(f)
    assert d['mode'] == 'REPLAY'


def test_manifest_hashes_match_files():
    import hashlib
    b = _builder()
    d = _data(b.build_outputs())
    for f in d['manifest']:
        with open(os.path.join(ROOT, f['path']), 'rb') as fh:
            assert hashlib.sha256(fh.read()).hexdigest() == f['sha256']


def test_no_machine_paths_in_any_published_file():
    b = _builder()
    leak = b.LEAK
    for path, content in b.build_outputs().items():
        if path.endswith('.zip'):
            continue
        assert not leak.search(content.decode('utf-8', 'replace')), path
    for name in ('index.html', 'app.js', 'style.css'):
        with open(os.path.join(ROOT, 'site', name), encoding='utf-8') as f:
            assert not leak.search(f.read()), name


def test_page_never_claims_live_execution_and_inserts_evidence_as_text():
    with open(os.path.join(ROOT, 'site', 'index.html'), encoding='utf-8') as f:
        html = f.read()
    with open(os.path.join(ROOT, 'site', 'app.js'), encoding='utf-8') as f:
        js = f.read()
    assert 'REPLAY MODE' in html
    assert 'innerHTML' not in js and 'eval(' not in js
    assert 'fetch(' not in js  # no backend calls: the page cannot pretend to execute anything


def test_headline_counts_match_recorded_tallies():
    """Recompute the page's headline numbers the way app.js does and compare with the files."""
    b = _builder()
    d = _data(b.build_outputs())
    expected = {'cobol-python': (17, 19, 6, 0), 'js-python': (9, 11, 4, 0)}
    for pid, (caught, regs, approved_ok, false_alarms) in expected.items():
        cards = d['pairs'][pid]['cards']
        r = [c for c in cards if c['kind'] == 'regression' and not c['equivalent']]
        assert (sum(c['verdict'] == 'PORT_DEFECT' for c in r), len(r)) == (caught, regs)
        assert sum(c['kind'] == 'approved' and c['verdict'] == 'APPROVED_DIVERGENCE' for c in cards) == approved_ok
        assert sum((c['kind'] == 'approved' or c['equivalent']) and c['verdict'] == 'PORT_DEFECT' for c in cards) == false_alarms


def test_bundle_is_stored_so_bytes_match_on_every_os():
    """Deflate output differs between zlib builds; the Pages CI on Linux must reproduce the zip."""
    import io
    import zipfile
    b = _builder()
    z = zipfile.ZipFile(io.BytesIO(b.build_outputs()['downloads/revive-evidence-bundle.zip']))
    assert z.infolist() and all(i.compress_type == zipfile.ZIP_STORED for i in z.infolist())
    assert z.testzip() is None
