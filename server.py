"""
REVIVE: The Séance Engine — Local Execution Server
Kiroween 2026 · Resurrection Category

Binds to 127.0.0.1 only, unless started with --hosted (see HOSTED below). Exposes:
  GET  /           → seance.html (full UI)
  GET  /health     → {"status": "ok", "cobol": bool, "python": bool}
  POST /api/compare → Run real COBOL + Python on submitted invoice, return diff
  POST /api/trace   → LIVE: raw 80-col records -> field-level diff + rule explanations
  POST /api/demo    → LIVE: signature demonstration (fuzz/demo.py), bounded
  POST /api/casefile → LIVE: Forensic Case File (three-way verdict + counterfactual proof)
  GET  /api/ports    → ports a case file can test: canonical + catalogue mutant ids
  GET  /api/evidence        → REPLAY: summary of saved evidence files + live hashes
  GET  /api/counterexamples → REPLAY: saved counterexample list
  GET  /api/counterexample?file=NAME.dat → REPLAY: one saved counterexample

Safety:
  - No shell=True anywhere
  - Subprocess timeouts enforced
  - Request body capped at 64 KB
  - Inputs validated before touching the filesystem
  - COBOL runs in a temp directory, cleaned up after each request
  - All paths are constructed with os.path.join, never string concatenation
"""

from __future__ import annotations

import collections
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

# ── Paths ─────────────────────────────────────────────────────────────────────

ROOT      = os.path.dirname(os.path.abspath(__file__))
COBOL_DIR = os.path.join(ROOT, 'cobol')
PYTHON_DIR = os.path.join(ROOT, 'python')
UI_FILE   = os.path.join(ROOT, 'ui', 'seance.html')

if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# Platform-specific COBOL paths (Windows: Chocolatey GnuCOBOL + invoice.exe; Linux: package
# GnuCOBOL + cobol/invoice). See fuzz/cobol_platform.py.
from fuzz import cobol_platform as _cp  # noqa: E402

INVOICE_EXE = _cp.INVOICE_BIN
INVOICE_BIN_REL = 'cobol/' + os.path.basename(INVOICE_EXE)

# ── Limits ────────────────────────────────────────────────────────────────────

MAX_REQUEST_BYTES = 64 * 1024      # 64 KB
COBOL_TIMEOUT_SEC = 10
PYTHON_TIMEOUT_SEC = 10
MAX_ITEMS = 20
MAX_CUSTOMER_LEN = 30
MAX_INVOICE_NUM = 999999
MAX_TRACE_RECORDS = 200

EVIDENCE_DIR = os.path.join(ROOT, 'evidence')
CX_DIR = os.path.join(EVIDENCE_DIR, 'counterexamples')
CX_NAME = re.compile(r'^[A-Za-z0-9_.-]{1,120}\.dat$')
LOCAL_ORIGIN = re.compile(r'^http://(127\.0\.0\.1|localhost)(:\d{1,5})?$')

# ── Hosted mode (python server.py --hosted ...) ───────────────────────────────
# Off by default: the local server is unchanged. In hosted mode:
#   * only the routes in HOSTED_ROUTES answer (UI, health, saved evidence, trace, the case file
#     and the Blind Challenge). Ports are catalogue ids only; no code text is ever accepted;
#   * trace and case-file POSTs are serialised by ONE lock (409 when busy), and the challenge
#     keeps its own one-run-at-a-time rule, so at most two COBOL users run at once;
#   * a per-client sliding-window rate limit applies to POSTs (a courtesy limit: the client
#     address comes from X-Forwarded-For only with --trust-proxy, and that header can be forged;
#     the locks above are the hard bound);
#   * no route writes files (case files are returned, not saved).
HOSTED = {'on': False, 'origins': frozenset(), 'trust_proxy': False}
HOSTED_ROUTES = {('GET', '/'), ('GET', '/index.html'), ('GET', '/health'), ('GET', '/api/evidence'),
                 ('GET', '/api/counterexamples'), ('GET', '/api/counterexample'), ('GET', '/api/ports'),
                 ('GET', '/api/challenge/cards'), ('GET', '/api/challenge/status'),
                 ('GET', '/api/challenge/reveal'), ('GET', '/api/pairs'), ('GET', '/api/pair/source'),
                 ('POST', '/api/casefile'), ('POST', '/api/trace'),
                 ('POST', '/api/challenge/start')}
RATE_WINDOW_SEC, RATE_MAX_POSTS, RATE_MAX_CHALLENGES = 600, 40, 6
_HEAVY_LOCK = threading.Lock()
_RATE: dict = {}
_RATE_LOCK = threading.Lock()


def _origin_allowed(origin) -> bool:
    return origin is None or bool(LOCAL_ORIGIN.match(origin)) or (HOSTED['on'] and origin in HOSTED['origins'])


def _rate_ok(client: str, kind: str, now: float | None = None) -> bool:
    import time
    now = time.time() if now is None else now
    with _RATE_LOCK:
        if len(_RATE) > 5000:          # bound memory: forget everyone idle for a full window
            for k in [k for k, v in _RATE.items() if not v or now - v[-1][0] > RATE_WINDOW_SEC]:
                del _RATE[k]
        hits = [h for h in _RATE.get(client, []) if now - h[0] < RATE_WINDOW_SEC]
        limit_all = len(hits) >= RATE_MAX_POSTS
        limit_ch = kind == 'challenge' and sum(1 for h in hits if h[1] == 'challenge') >= RATE_MAX_CHALLENGES
        if not (limit_all or limit_ch):
            hits.append((now, kind))
        _RATE[client] = hits
        return not (limit_all or limit_ch)
_DEMO_LOCK = threading.Lock()
_CASE_LOCK = threading.Lock()

# Case files built on this page, kept in memory only (never written) so that Court, Copilot and the
# assurance view can read the live result by id. Bounded; oldest entries are dropped first.
MAX_SESSIONS = 16
SESSION_RE = re.compile(r'^[0-9a-f]{12}$')
_SESSIONS: 'collections.OrderedDict[str, dict]' = collections.OrderedDict()
_SESSION_LOCK = threading.Lock()


def remember_session(case_file: dict) -> str:
    """Keep one live case file under a content-derived id and return the id."""
    import hashlib
    sid = hashlib.sha256(json.dumps(case_file, sort_keys=True, default=str).encode('utf-8')).hexdigest()[:12]
    with _SESSION_LOCK:
        _SESSIONS[sid] = case_file
        _SESSIONS.move_to_end(sid)
        while len(_SESSIONS) > MAX_SESSIONS:
            _SESSIONS.popitem(last=False)
    return sid


def session_doc(sid) -> dict:
    """The live case file for a session id. Raises ValueError (HTTP 400) for a bad or unknown id."""
    if not isinstance(sid, str) or not SESSION_RE.match(sid):
        raise ValueError('session id has an invalid form')
    with _SESSION_LOCK:
        doc = _SESSIONS.get(sid)
    if doc is None:
        raise ValueError('session id is unknown: build a case file on this page first')
    return doc


def _case_extras(cf: dict) -> dict:
    """Flat fields that Copilot and the assurance report read, taken from one case file."""
    cfact = cf.get('counterfactual') or {}
    return {'proof': cfact.get('proof'), 'causal_rules': cfact.get('causal_rules') or [],
            'approvals': cf.get('approvals') or []}


def remember_casefile(cf: dict) -> str:
    """Session id for ONE live case file (POST /api/casefile)."""
    fin = cf.get('financial_impact') or {}
    entry = {'case_file': cf, 'verdict': cf.get('verdict'), 'verdict_reason': cf.get('verdict_reason'),
             'money': list(fin.get('fields') or []) if fin.get('observed') else [],
             'ledger_rules_input': [r.get('rule') for r in cf.get('detected_rules') or []],
             'minimal_records': list((cf.get('input') or {}).get('records') or []), **_case_extras(cf)}
    return remember_session({'pair': cf.get('pair') or 'cobol-python', 'verdict': cf.get('verdict'), 'cases': [entry]})


def remember_challenge(sealed: dict, pair_id: str) -> str:
    """Session id for the sealed result of one finished challenge run (no card identity inside)."""
    doc = {k: v for k, v in sealed.items() if k != 'cases'}
    doc['pair'] = pair_id
    doc['cases'] = [{**c, **_case_extras(c.get('case_file') or {})} for c in sealed.get('cases') or []]
    return remember_session(doc)


if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


# ── Blind Challenge (spec: .kiro/specs/blind-defect-challenge/) ───────────────
# The deck (card id -> port) lives only here. Nothing that identifies a port is sent
# before a run has finished; the reveal has its own endpoint.
class ChallengeHost:
    MAX_EVENTS = 2000

    def __init__(self, seed: int | None = None):
        self.lock = threading.Lock()
        self.seed = seed
        self.decks: dict[str, dict] = {}       # one sealed deck per migration pair
        self.runs: dict[str, dict] = {}
        self.active: str | None = None         # ONE run at a time across all pairs

    @property
    def deck(self):
        return self.decks.get('cobol-python')

    def cards(self, pair_id: str = 'cobol-python') -> dict:
        if pair_id not in self.decks:
            if pair_id == 'cobol-python':
                from fuzz.challenge import deal
                self.decks[pair_id] = deal(self.seed)
            else:
                from engine.challenge import deal
                from engine.pairs import get_pair
                self.decks[pair_id] = deal(get_pair(pair_id), self.seed)
        return self.decks[pair_id]

    def start(self, card_id: str, pair_id: str = 'cobol-python') -> tuple[int, dict]:
        import time
        import uuid
        from engine.pairs import pair_ids
        if pair_id not in pair_ids():
            return 400, {'error': 'unknown migration pair'}
        deck = self.cards(pair_id)
        if card_id not in deck:
            return 400, {'error': 'unknown card'}
        with self.lock:
            if self.active and self.runs[self.active]['state'] == 'running':
                return 409, {'error': 'a challenge is already running', 'run': self.active}
            run_id = uuid.uuid4().hex[:12]
            run = {'id': run_id, 'card': card_id, 'pair': pair_id, 'state': 'running', 'events': [], 'started': time.time(),
                   'result': None, 'reveal': None, 'error': None}
            self.runs[run_id], self.active = run, run_id

        def on_event(e: dict) -> None:
            if len(run['events']) < self.MAX_EVENTS:
                run['events'].append({'t': round(time.time() - run['started'], 2), **e})

        def work() -> None:
            try:
                if pair_id == 'cobol-python':
                    from fuzz.challenge import run_card
                    out = run_card(card_id, deck[card_id], on_event=on_event)
                else:
                    from engine.challenge import run_card as eng_run
                    from engine.pairs import get_pair
                    out = eng_run(get_pair(pair_id), card_id, deck[card_id], on_event=on_event)
                run['result'], run['reveal'] = out['sealed'], out['reveal']
                run['case_files'] = out['case_files']
                run['session'] = remember_challenge(out['sealed'], pair_id)
                run['state'] = 'done'
            except Exception as e:  # noqa: BLE001
                run['error'] = f'{type(e).__name__}: {e}'
                run['state'] = 'error'
            run['seconds'] = round(time.time() - run['started'], 1)

        threading.Thread(target=work, name=f'challenge-{run_id}', daemon=True).start()
        return 200, {'run': run_id, 'card': card_id, 'pair': pair_id}

    def status(self, run_id: str, since: int) -> tuple[int, dict]:
        run = self.runs.get(run_id)
        if run is None:
            return 404, {'error': 'unknown run'}
        ev = run['events']
        body = {'run': run_id, 'card': run['card'], 'state': run['state'], 'events': ev[since:],
                'next': len(ev), 'error': run['error']}
        if run['state'] == 'done':
            body['result'], body['seconds'] = run['result'], run.get('seconds')
            body['session'] = run.get('session')
        return 200, body

    def reveal(self, run_id: str) -> tuple[int, dict]:
        run = self.runs.get(run_id)
        if run is None:
            return 404, {'error': 'unknown run'}
        if run['state'] != 'done':
            return 409, {'error': 'the card is revealed only after the run has finished'}
        return 200, run['reveal']


CHALLENGE = ChallengeHost()


def pairs_summary() -> list[dict]:
    """Registered migration pairs only (engine/pairs.py); 'available' = legacy runtime present."""
    from engine.pairs import get_pair, pair_ids
    out = []
    for pid in pair_ids():
        p = get_pair(pid)
        if pid == 'cobol-python':
            avail = os.path.isfile(INVOICE_EXE)
        else:
            import shutil as _sh
            avail = _sh.which('node') is not None
        cards = len(p.mutants) + 1 + len(p.ledger()['by_switch'])
        out.append({'id': pid, 'title': p.title, 'source_lang': p.source_lang, 'target_lang': p.target_lang,
                    'source_file': p.source_file, 'port_file': p.port_file, 'cards': cards, 'available': avail,
                    'declared': [{'rule': r, 'title': e.get('title') or _rule_title(pid, r), 'decision': e['decision']}
                                 for r, e in p.ledger()['by_rule'].items()],
                    'recorded': recorded_results(pid)})
    return out


_RECORDED: dict[str, Any] = {}


def recorded_results(pair_id: str, evidence_dir: str | None = None) -> dict | None:
    """Measured results of the newest COMPLETE full-deck run whose fingerprint equals the code as it
    is now (same files, seed, plan, time limit). Older runs of different code are never shown."""
    evidence_dir = evidence_dir or os.path.join(ROOT, 'evidence')
    files = sorted(glob.glob(os.path.join(evidence_dir, 'challenge-results-*.json')))
    key = (pair_id, evidence_dir, tuple((f, os.path.getsize(f)) for f in files))  # cache key only; selection is by fingerprint
    if _RECORDED.get(pair_id, (None,))[0] == key:
        return _RECORDED[pair_id][1]
    found = None
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location('_challenge_all', os.path.join(ROOT, 'scripts', 'challenge_all.py'))
        ca = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ca)
        for f in reversed(files):
            with open(f, encoding='utf-8') as fh:
                d = json.load(fh)
            if d.get('pair', 'cobol-python') != pair_id or not d.get('complete') or d.get('only'):
                continue
            if d.get('cards_recorded') != d.get('cards_expected'):
                continue
            fp = ca.fingerprint(d['seed'], d['time_limit_seconds_per_card'], pair_id)['sha256']
            if fp != d.get('fingerprint_sha256'):
                continue
            g = d['groups']
            n = lambda v: len(v) if isinstance(v, (list, dict)) else int(v or 0)  # noqa: E731
            eq = set(g.get('equivalent_mutants') or {})  # equivalent changes are not regressions
            held_all = list(g['unresolved_held_for_review'])
            held_eq = [x for x in held_all if x in eq]
            caught, missed = n(g['regressions_caught']), n(g['regressions_missed'])
            held = len(held_all) - len(held_eq)
            found = {'file': 'evidence/' + os.path.basename(f), 'utc': d.get('utc'), 'seed': d['seed'],
                     'cards': d['cards_recorded'], 'regressions': caught + missed + held, 'caught': caught,
                     'missed': missed, 'held': held, 'approved_recognised': n(g['approved_recognised']),
                     'approved_total': len(get_pair_ledger_switches(pair_id)),
                     'false_alarms': n(g['false_alarms']), 'equivalent_held': held_eq,
                     'golden_tests_would_ship': n(g['golden_tests_would_ship'])}
            break
    except Exception as e:  # never break /api/pairs over evidence bookkeeping
        found = {'error': f'{type(e).__name__}: {e}'}
    _RECORDED[pair_id] = (key, found)
    return found


def get_pair_ledger_switches(pair_id: str) -> list:
    """Cards that are approved releases (canonical port + FIX-<switch> releases)."""
    from engine.challenge import card_table
    from engine.pairs import get_pair
    return [c['port'] for c in card_table(get_pair(pair_id)) if c['kind'] == 'approved']


def _rule_title(pair_id: str, rule: str) -> str:
    if pair_id == 'cobol-python':
        from fuzz.explain import RULES
        return RULES.get(rule, {}).get('title', rule)
    return rule


def pair_source(pair_id: str, which: str):
    """Read-only view of a registered pair's legacy program or shipped port (no other file)."""
    from engine.pairs import get_pair, pair_ids
    if pair_id not in pair_ids() or which not in ('legacy', 'port'):
        return None, 'unknown pair or file'
    p = get_pair(pair_id)
    rel = p.source_file if which == 'legacy' else p.port_file
    with open(os.path.join(ROOT, *rel.split('/')), encoding='utf-8', errors='replace') as f:
        text = f.read()
    return {'pair': pair_id, 'which': which, 'path': rel, 'language': p.source_lang if which == 'legacy' else p.target_lang,
            'text': text[:200_000]}, None

# ── COBOL environment ─────────────────────────────────────────────────────────

def _cobol_env() -> dict:
    return _cp.cobol_env()


def cobol_available() -> bool:
    try:
        r = subprocess.run(
            [INVOICE_EXE, '--version'],
            capture_output=True, timeout=5, env=_cobol_env()
        )
        # invoice.exe doesn't accept --version; just check it exists and is executable
        return os.path.isfile(INVOICE_EXE)
    except Exception:
        return os.path.isfile(INVOICE_EXE)


def python_available() -> bool:
    invoice_py = os.path.join(PYTHON_DIR, 'invoice.py')
    return os.path.isfile(invoice_py)


# ── Record builders ───────────────────────────────────────────────────────────

def _pad80(s: str) -> str:
    return s.ljust(80)[:80]


def build_records(invoice: dict) -> list[str]:
    """
    Convert validated invoice dict to COBOL fixed-width records.
    invoice = {inv_num, customer, disc_int, tax_int, items: [{desc, qty, price_cents}]}
    """
    inv_num  = invoice['inv_num']
    customer = invoice['customer'].ljust(30)[:30]
    n_items  = len(invoice['items'])
    disc_int = invoice['disc_int']
    tax_int  = invoice['tax_int']

    hdr = _pad80(
        'H'
        + str(inv_num).zfill(6)
        + customer
        + str(n_items).zfill(2)
        + str(disc_int).zfill(4)
        + str(tax_int).zfill(4)
    )
    recs = [hdr]
    for it in invoice['items']:
        desc        = it['desc'].ljust(20)[:20]
        qty         = str(it['qty']).zfill(4)
        price_cents = str(it['price_cents']).zfill(8)
        recs.append(_pad80('I' + desc + qty + price_cents))
    return recs


# ── COBOL execution ───────────────────────────────────────────────────────────

def run_cobol(records: list[str]) -> tuple[list[str], str | None]:
    """
    Write records to a temp dir, run invoice.exe, return (output_lines, error).
    Cleans up temp dir regardless of outcome.
    """
    tmpdir = tempfile.mkdtemp(prefix='revive_cobol_')
    try:
        inp = os.path.join(tmpdir, 'input.dat')
        out = os.path.join(tmpdir, 'output.txt')

        with open(inp, 'w', encoding='ascii', errors='replace') as f:
            for rec in records:
                f.write(rec + '\n')

        # Copy invoice.exe and required DLLs into tmpdir so it can find them
        # Simpler: run from COBOL_DIR with overridden file paths via env vars
        # GnuCOBOL uses hardcoded filenames "input.dat" / "output.txt" in CWD
        # So copy exe + staged files to tmpdir and run there
        exe = _cp.stage(tmpdir)   # binary (+ runtime DLLs on Windows)

        result = subprocess.run(
            [exe],
            capture_output=True, text=True,
            timeout=COBOL_TIMEOUT_SEC,
            cwd=tmpdir,
            env=_cobol_env(),
        )

        if result.returncode != 0:
            stderr = result.stderr.strip()
            return [], f"COBOL exit {result.returncode}: {stderr}"

        if not os.path.isfile(out):
            return [], "COBOL produced no output file"

        with open(out, encoding='ascii', errors='replace') as f:
            lines = [l.rstrip('\r\n') for l in f]
        return lines, None

    except subprocess.TimeoutExpired:
        return [], f"COBOL timed out after {COBOL_TIMEOUT_SEC}s"
    except Exception as e:
        return [], f"COBOL error: {e}"
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


# ── Python execution ──────────────────────────────────────────────────────────

def run_python(records: list[str]) -> tuple[list[str], str | None]:
    """
    Run invoice.py process() on records, return (output_lines, error).
    Imports in-process for speed; uses a fresh import to avoid state leakage.
    """
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            'invoice_fresh',
            os.path.join(PYTHON_DIR, 'invoice.py')
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        lines = module.process(records)
        return lines, None
    except Exception as e:
        return [], f"Python error: {e}"


# ── Diff ──────────────────────────────────────────────────────────────────────

def diff_outputs(cobol: list[str], python: list[str]) -> dict:
    """Compare two output line lists, return structured diff."""
    maxlen   = max(len(cobol), len(python), 1)
    diffs    = []
    matches  = 0
    for i in range(maxlen):
        c = cobol[i]  if i < len(cobol)  else '<missing>'
        p = python[i] if i < len(python) else '<missing>'
        if c == p:
            matches += 1
        else:
            diffs.append({'line': i + 1, 'cobol': c, 'python': p})
    return {
        'total_lines':  maxlen,
        'matches':      matches,
        'mismatches':   len(diffs),
        'identical':    len(diffs) == 0,
        'diff_lines':   diffs[:50],   # cap at 50 diff lines in response
    }


# ── Input validation ──────────────────────────────────────────────────────────

def validate_invoice(data: Any) -> tuple[dict | None, str | None]:
    """Validate and normalise incoming invoice JSON. Returns (invoice, error)."""
    if not isinstance(data, dict):
        return None, "Body must be a JSON object"

    # Invoice number
    inv_num = data.get('inv_num', 1)
    if not isinstance(inv_num, int) or not (1 <= inv_num <= MAX_INVOICE_NUM):
        return None, f"inv_num must be 1–{MAX_INVOICE_NUM}"

    # Customer
    customer = str(data.get('customer', '')).strip()
    if len(customer) > MAX_CUSTOMER_LEN:
        return None, f"customer max {MAX_CUSTOMER_LEN} chars"

    # Rates: accept float percentage e.g. 10.0 -> disc_int = 1000
    def to_rate_int(key: str) -> tuple[int | None, str | None]:
        val = data.get(key, 0)
        if not isinstance(val, (int, float)) or val < 0 or val > 99.99:
            return None, f"{key} must be 0–99.99"
        return round(float(val) * 100), None

    disc_int, err = to_rate_int('disc_pct')
    if err: return None, err
    tax_int,  err = to_rate_int('tax_pct')
    if err: return None, err

    # Items
    raw_items = data.get('items', [])
    if not isinstance(raw_items, list) or len(raw_items) == 0:
        return None, "items must be a non-empty list"
    if len(raw_items) > MAX_ITEMS:
        return None, f"max {MAX_ITEMS} items"

    items = []
    for idx, it in enumerate(raw_items):
        if not isinstance(it, dict):
            return None, f"item[{idx}] must be an object"
        desc = str(it.get('desc', '')).strip()[:20]
        qty  = it.get('qty', 0)
        price = it.get('price', 0)   # float, e.g. 100.00

        if not isinstance(qty, (int, float)) or int(qty) < 0 or int(qty) > 9999:
            return None, f"item[{idx}].qty must be 0–9999"
        if not isinstance(price, (int, float)) or price < 0 or price > 999999.99:
            return None, f"item[{idx}].price must be 0–999999.99"

        price_cents = round(float(price) * 100)
        items.append({'desc': desc, 'qty': int(qty), 'price_cents': price_cents})

    return {
        'inv_num':  inv_num,
        'customer': customer,
        'disc_int': disc_int,
        'tax_int':  tax_int,
        'items':    items,
    }, None


# ── Séance Trace 2.0 helpers ──────────────────────────────────────────────────

def validate_records(data: Any) -> tuple[list[str] | None, str | None]:
    """Raw records for /api/trace: list of printable-ASCII strings, max 80 chars each."""
    if not isinstance(data, dict) or not isinstance(data.get('records'), list):
        return None, "body must be {\"records\": [string, ...]}"
    recs = data['records']
    if not 1 <= len(recs) <= MAX_TRACE_RECORDS:
        return None, f"records must contain 1–{MAX_TRACE_RECORDS} entries"
    out = []
    for k, r in enumerate(recs, 1):
        if not isinstance(r, str):
            return None, f"record {k} must be a string"
        r = r.rstrip('\r\n')
        if len(r) > 80:
            return None, f"record {k} is longer than 80 characters"
        if any(not (32 <= ord(ch) <= 126) for ch in r):
            return None, f"record {k} contains non-printable or non-ASCII characters"
        out.append(r)
    return out, None


def trace_records(records: list[str]) -> dict:
    """LIVE: run real COBOL and Python on raw records, classify every field."""
    from fuzz.compare import classify
    from fuzz.explain import explain, inspect_records
    from fuzz.oracle import CobolOracle, load_module, run_python as run_mod

    with CobolOracle() as oracle:
        c = oracle.run(records)
    p = run_mod(load_module(None, 'invoice_trace'), records)
    res = classify(c, p)
    res['python_lines'] = p['lines']
    return {
        'mode': 'LIVE LOCAL EXECUTION',
        'verdict': res['verdict'],
        'categories': res.get('categories', {}),
        'diffs': res['diffs'][:60],
        'diff_count': len(res['diffs']),
        'cobol': {'output': c['lines'] or [], 'partial_output': c.get('partial_lines') or [],
                  'error': c['error'], 'rc': c['rc']},
        'python': {'output': p['lines'] or [], 'error': p['error']},
        'records': records,
        'inspect': inspect_records(records),
        'explanation': explain(records, res),
        'scope_note': 'Identical output proves agreement for THIS input only, not full equivalence.',
    }


def _sha(path: str) -> str | None:
    if not os.path.isfile(path):
        return None
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        h.update(f.read())
    return h.hexdigest()


def _load_json(path: str) -> dict | None:
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _select(paths: list[str], require=None) -> str | None:
    """Pick the best evidence file by content, never mtime (B1; fuzz/evidence_select.py)."""
    from fuzz.evidence_select import select
    return select(paths, _sha(os.path.join(PYTHON_DIR, 'invoice.py')), require)[0]


def _latest(pattern: str) -> str | None:
    return _select(glob.glob(os.path.join(EVIDENCE_DIR, pattern)))


def evidence_summary() -> dict:
    """REPLAY: what the saved evidence files say. Hashes are computed now."""
    from fuzz.explain import RULES

    def fuzz_brief(path):
        d = _load_json(path) if path else None
        if not d:
            return None
        return {'file': os.path.relpath(path, ROOT), 'verdicts': d.get('verdict_counts'),
                'comparisons': d.get('executed_comparisons'), 'passed': d.get('passed'),
                'failed': d.get('failed'), 'duration_seconds': d.get('duration_seconds'),
                'invoice_py_sha256': (d.get('hashes_sha256') or {}).get('python/invoice.py'),
                'stop_reason': d.get('stop_reason'), 'min_free_mb_seen': d.get('min_free_mb_seen'),
                'accounting': d.get('accounting'), 'reproduce': d.get('reproduce')}

    def mut_brief(path):
        d = _load_json(path) if path else None
        if not d:
            return None
        return {'file': os.path.relpath(path, ROOT), 'counts': d.get('counts'),
                'mutation_score': d.get('mutation_score'), 'corpus': d.get('corpus'),
                'stop_reason': d.get('stop_reason'), 'invoice_py_sha256': d.get('invoice_py_sha256'),
                'mutants': [{k: m.get(k) for k in ('id', 'name', 'status', 'killed_by_golden',
                                                   'fuzz_cases_killing', 'footer_cases_killing',
                                                   'contracts_failed', 'expected_equivalent')}
                            for m in d.get('mutants', [])],
                'reproduce': d.get('reproduce')}

    def cf_brief(path):
        d = _load_json(path) if path else None
        if not d or d.get('port') != 'canonical':
            return None
        return {'file': os.path.relpath(path, ROOT), 'executed': d.get('executed'),
                'forensic_verdicts': d.get('forensic_verdicts'), 'proof_counts': d.get('proof_counts'),
                'causal_rule_counts': d.get('causal_rule_counts'), 'detector_agreement': d.get('detector_agreement'),
                'accounting': d.get('accounting'), 'stop_reason': d.get('stop_reason'),
                'invoice_py_sha256': (d.get('hashes_sha256') or {}).get('python/invoice.py'),
                'reproduce': d.get('reproduce')}

    def nc_brief(path):
        d = _load_json(path) if path else None
        if not d:
            return None
        return {'file': os.path.relpath(path, ROOT), 'summary': d.get('summary'), 'count': d.get('count'),
                'stop_reason': d.get('stop_reason'),
                'invoice_py_sha256': (d.get('hashes_sha256') or {}).get('python/invoice.py'),
                'mutants': [{k: m.get(k) for k in ('id', 'name', 'verdicts', 'port_defect_cases',
                                                   'hidden_by_input_rules', 'caught', 'expected_equivalent')}
                            for m in d.get('mutants', [])],
                'reproduce': d.get('reproduce')}

    mut_path = _select(glob.glob(os.path.join(EVIDENCE_DIR, 'mutations-*.json')),
                       require=lambda d: d.get('stop_reason') == 'completed')
    report = _load_json(os.path.join(EVIDENCE_DIR, 'report.json'))
    return {
        'mode': 'REPLAY',
        'note': 'Values below are read from saved evidence files produced by real runs. '
                'Nothing here was executed by this request except the SHA-256 hashes.',
        'fuzz_valid': fuzz_brief(_latest('fuzz-valid-s*-n1000-*.json')),
        'fuzz_adversarial': fuzz_brief(_latest('fuzz-adversarial-s*-n1000-*.json')),
        'mutations': mut_brief(mut_path),
        'counterfactual_valid': cf_brief(_latest('counterfactual-valid-s*-n1000*.json')),
        'counterfactual_adversarial': cf_brief(_latest('counterfactual-adversarial-s*-n1000*.json')),
        'counterfactual_negative_control': nc_brief(_latest('counterfactual-negative-control-*.json')),
        'demo': _load_json(_latest('demo-signature-*.json')) if _latest('demo-signature-*.json') else None,
        'report': {k: report.get(k) for k in ('generated_at', 'gates', 'tests')} if report else None,
        'rules': RULES,
        'hashes_now': {
            'cobol/invoice.cob': _sha(os.path.join(COBOL_DIR, 'invoice.cob')),
            INVOICE_BIN_REL: _sha(INVOICE_EXE),
            'python/invoice.py': _sha(os.path.join(PYTHON_DIR, 'invoice.py')),
            **{f'golden/output_{s}.txt': _sha(os.path.join(ROOT, 'golden', f'output_{s}.txt'))
               for s in ('basic', 'edge', 'invalid', 'rounding')},
        },
    }


# Counterexample file -> register rule(s) it demonstrates (see tests/test_fuzz_smoke.py)
CX_RULES = {
    'cx-adversarial-s2026-i2-financial.dat': ['D1', 'D2'],
    'cx-blank_or_unknown-s2026-i0-financial.dat': ['D1'],
    'cx-count_more-s2026-i0-financial.dat': ['D2'],
    'cx-truncated_eof-s2026-i0-cobol_fail.dat': ['D3'],
    'manual-d4-line-total-wraps.dat': ['D4'],
    'cx-wide_line_total-s2026-i0-financial.dat': ['D4', 'D4b', 'D5'],
    'manual-d5-overflow-stale-footer.dat': ['D5'],
    'cx-wide_grand_total-s2026-i0-financial.dat': ['D6'],
    'cx-adversarial-s2026-i0-py_crash.dat': ['D7'],
    'cx-junk_numeric-s2026-i19-financial.dat': ['D8'],
    'cx-leading_space_text-s2026-i0-text.dat': ['D9'],
    'mut-M8-s2026.dat': ['M8'],
}


def list_counterexamples() -> dict:
    items = []
    for path in sorted(glob.glob(os.path.join(CX_DIR, '*.dat'))):
        name = os.path.basename(path)
        meta = _load_json(path[:-4] + '.json') or {}
        items.append({'file': name, 'rules': CX_RULES.get(name, []),
                      'recorded_verdict': meta.get('verdict'), 'has_json': bool(meta)})
    items.sort(key=lambda x: (not x['rules'], x['file']))
    return {'mode': 'REPLAY', 'count': len(items), 'items': items}


def load_counterexample(name: str) -> tuple[dict | None, str | None]:
    if not CX_NAME.match(name or ''):
        return None, 'invalid counterexample name'
    path = os.path.join(CX_DIR, name)
    if os.path.dirname(os.path.abspath(path)) != os.path.abspath(CX_DIR) or not os.path.isfile(path):
        return None, 'counterexample not found'
    with open(path, encoding='ascii', errors='replace') as f:
        records = [ln.rstrip('\r\n') for ln in f]
    meta = _load_json(path[:-4] + '.json')
    return {'mode': 'REPLAY', 'file': name, 'rules': CX_RULES.get(name, []), 'records': records,
            'recorded': meta, 'note': 'Recorded outputs come from the run that saved this file. '
                                      'Use "Re-run live" to execute it again now.'}, None


def repair_audit() -> dict | None:
    """Summary of the newest evidence/repair-audit-*.json (scripts/repair_audit.py): per card whether the proposal is the shipped
    code, a text-only variant, or behaves differently, and whether it passed the reverifier on a new seed. Ports stay hidden."""
    files = sorted(glob.glob(os.path.join(ROOT, 'evidence', 'repair-audit-2*.json')))
    if not files:
        return None
    try:
        with open(files[-1], encoding='utf-8') as f:
            d = json.load(f)
        return {'run_id': os.path.splitext(os.path.basename(files[-1]))[0],
                'evidence_path': os.path.relpath(files[-1], ROOT).replace('\\', '/'),
                'reverify_seed': d['reverify_seed'], 'note': d['note'],
                'pairs': [{'pair': p['pair'], 'proposals': p['proposals'], 'identical_to_shipped': p['identical_to_shipped'],
                           'equivalent_variant': p['equivalent_variant'], 'behaviour_differs': p['behaviour_differs'],
                           'reverified_on_new_seed': p['reverified_on_new_seed'],
                           'cards': [{'card_no': r['card_no'], 'classification': r['classification'],
                                      'inputs_where_output_differs': (r.get('behaviour_vs_shipped_port') or {}).get('inputs_where_output_differs'),
                                      'reverified_new_seed': (r.get('reverification_new_seed') or {}).get('status')}
                                     for r in p['rows']]} for p in d['pairs']]}
    except (OSError, ValueError, KeyError):
        return None


def read_only_report(path: str, q: dict) -> tuple[int, Any]:
    """Court, Copilot and Assurance reads (spec: migration-court R1.7, R4, R6). Reads stored evidence only:
    nothing is executed here, no argument is a path, and every id is checked against an evidence index.
    Returns (status, dict) or (status, html_text) for ?format=html."""
    one = lambda k: (q.get(k) or [''])[0]  # noqa: E731
    try:
        if path == '/api/copilot/runs':
            from engine import copilot_fallback as cfb
            return 200, {'mode': 'REPLAY', 'label': cfb.LABEL, 'ai_model_used': False,
                         'questions': cfb.QUESTIONS, 'runs': cfb.runs()}
        if path == '/api/copilot/answer':
            from engine import copilot_fallback as cfb
            qid = one('q') or cfb.match_question(one('text'))
            if not qid:
                return 200, {'mode': 'REPLAY', 'label': cfb.LABEL, 'ai_model_used': False, 'question_id': None,
                             'answer': 'I can only answer five fixed questions from stored evidence: '
                                       + '; '.join(f'{k} {v}' for k, v in cfb.QUESTIONS.items()),
                             'suggestions': cfb.QUESTIONS, 'untrusted_data': {'typed': one('text')[:300]}}
            run = one('run')
            if run.startswith('session-'):
                doc = session_doc(run[len('session-'):])
                env = cfb.answer_doc(qid, doc, run, 'this page session (live engine result, not saved)')
                return 200, {'mode': 'LIVE', **env}
            return 200, {'mode': 'REPLAY', **cfb.answer(qid, run)}
        if path == '/api/repair':
            from engine import loop
            return 200, {'mode': 'REPLAY', 'recorded_runs': loop.recorded_repairs(), 'audit': repair_audit(),
                         'note': 'scripts/repair_all.py runs of every regression card; a repair is only a '
                                 'proposal and release always needs a human decision.'}
        if path == '/api/copilot/transcript':
            # One fixed file, no argument: the recorded K1 Copilot session, shown as REPLAY text.
            src = os.path.join(ROOT, 'docs', 'reviews', 'K1-transcript.md')
            if not os.path.isfile(src):
                return 404, {'error': 'no recorded Copilot session'}
            with open(src, encoding='utf-8') as f:
                text = f.read()
            return 200, {'mode': 'REPLAY', 'source': 'docs/reviews/K1-transcript.md', 'ai_model_used_now': False,
                         'text': text[:20000]}
        if path == '/api/court':
            from engine import court
            if one('run'):
                doc = session_doc(one('run'))
                recs = [court.from_case_file(c['case_file']) for c in doc.get('cases') or [] if c.get('case_file')]
                return 200, {'mode': 'LIVE', 'run': one('run'), 'cases': recs,
                             'release_ruling': court.release_ruling([r['ruling'] for r in recs]) if recs else 'CLEAR',
                             'wording': court.CLEAR_WORDING if not recs else None}
            if one('case'):
                return 200, court.stored_case(one('case'))
            return 200, {'mode': 'REPLAY', 'recorded_runs': court.recorded_runs(), 'case_files': court.case_files(),
                         'note': 'Rulings are re-computed from stored case files; recorded runs are '
                                 'scripts/court_all.py re-runs of every card.'}
        if path == '/api/assurance':
            from engine import assurance
            if one('section'):      # project-level frozen experiment report: stored evidence only, no argument is a path
                import frozen_experiment_report
                return 200, {'mode': 'REPLAY', **frozen_experiment_report.section(one('section'))}
            run = one('run')
            rep = (assurance.build(run, session_doc(run[len('session-'):])) if run.startswith('session-')
                   else assurance.build(run))
            if one('format') == 'html':
                return 200, assurance.render_html(rep)
            return 200, rep
    except (ValueError, KeyError) as e:   # BadRequest / AssuranceError / court id errors are ValueErrors
        return 400, {'error': str(e)}
    except Exception as e:  # noqa: BLE001 - never leak a traceback or a path to the client
        return 500, {'error': f'report could not be built ({type(e).__name__})'}
    return 404, {'error': 'not found'}


READ_ONLY_REPORTS = ('/api/copilot/runs', '/api/copilot/answer', '/api/copilot/transcript', '/api/court',
                     '/api/assurance', '/api/repair')
_SAFE_NAME = re.compile(r'[^A-Za-z0-9._-]+')


def _report_name(q: dict, ext: str) -> str:
    """Download file name for a report: built from the run id with every unsafe character replaced."""
    run = _SAFE_NAME.sub('_', (q.get('run') or q.get('case') or ['report'])[0])[:100] or 'report'
    return f'revive-assurance-{run}.{ext}'


# ── HTTP handler ──────────────────────────────────────────────────────────────

class SeanceHandler(BaseHTTPRequestHandler):

    def log_message(self, fmt, *args):
        # Quiet logging — only errors
        pass

    def _origin_ok(self) -> bool:
        """No Origin (curl, tests, same-origin GET), a local http origin, or (hosted mode) an
        origin given with --allowed-origin."""
        return _origin_allowed(self.headers.get('Origin'))

    def _cors(self) -> None:
        origin = self.headers.get('Origin')
        if origin and _origin_allowed(origin):
            self.send_header('Access-Control-Allow-Origin', origin)
            self.send_header('Vary', 'Origin')

    def _send_json(self, code: int, body: dict) -> None:
        data = json.dumps(body, default=str).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self._cors()
        self.end_headers()
        self.wfile.write(data)

    def _send_text(self, code: int, text: str, ctype: str, attachment: str | None = None) -> None:
        """Generated report text. HTML reports may contain untrusted case data (escaped); the CSP forbids
        any script or remote load in them anyway."""
        data = text.encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('X-Content-Type-Options', 'nosniff')
        if ctype.startswith('text/html'):
            self.send_header('Content-Security-Policy', "default-src 'none'; style-src 'unsafe-inline'")
        if attachment:
            self.send_header('Content-Disposition', f'attachment; filename="{attachment}"')
        self._cors()
        self.end_headers()
        self.wfile.write(data)

    def _send_html(self, code: int, path: str) -> None:
        try:
            with open(path, 'rb') as f:
                data = f.read()
            self.send_response(code)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except FileNotFoundError:
            self._send_json(404, {'error': 'UI file not found'})

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def _client(self) -> str:
        if HOSTED['trust_proxy']:
            fwd = (self.headers.get('X-Forwarded-For') or '').split(',')[0].strip()
            if fwd:
                return fwd[:64]
        return self.client_address[0]

    def _hosted_refused(self, method: str, path: str) -> bool:
        """In hosted mode: refuse routes outside HOSTED_ROUTES and rate-limit POSTs."""
        if not HOSTED['on']:
            return False
        if (method, path) not in HOSTED_ROUTES:
            self._send_json(404, {'error': 'not available in the hosted demo'})
            return True
        if method == 'POST' and not _rate_ok(self._client(), 'challenge' if path == '/api/challenge/start' else 'post'):
            self._send_json(429, {'error': 'too many requests from this client; try again in a few minutes'})
            return True
        return False

    def do_GET(self):
        url = urlparse(self.path)
        if self._hosted_refused('GET', url.path):
            return
        if url.path in ('/', '/index.html'):
            self._send_html(200, UI_FILE)
        elif url.path == '/health':
            self._send_json(200, {
                'status':  'ok',
                'cobol':   cobol_available(),
                'python':  python_available(),
                'version': 'REVIVE 2.0 · Kiroween 2026',
                'features': (['trace', 'evidence', 'counterexamples', 'casefile', 'challenge'] if HOSTED['on'] else
                             ['compare', 'trace', 'demo', 'evidence', 'counterexamples', 'casefile', 'challenge']),
                'hosted': HOSTED['on'],
                'platform': 'windows' if _cp.IS_WINDOWS else 'linux',
            })
        elif url.path == '/api/evidence':
            self._send_json(200, evidence_summary())
        elif url.path == '/api/counterexamples':
            self._send_json(200, list_counterexamples())
        elif url.path == '/api/ports':
            from mutations.catalog import MUTANTS
            self._send_json(200, {'ports': [{'id': 'canonical', 'name': 'python/invoice.py (canonical port)'}]
                                  + [{'id': m['id'], 'name': f"{m['id']}: {m['name']} (seeded flaw)"} for m in MUTANTS]})
        elif url.path == '/api/pairs':
            self._send_json(200, {'pairs': pairs_summary()})
        elif url.path == '/api/pair/source':
            q = parse_qs(url.query)
            body, err = pair_source((q.get('pair') or [''])[0], (q.get('which') or [''])[0])
            self._send_json(200 if body else 404, body or {'error': err})
        elif url.path == '/api/challenge/cards':
            pair_id = (parse_qs(url.query).get('pair') or ['cobol-python'])[0]
            from engine.pairs import pair_ids
            if pair_id not in pair_ids():
                self._send_json(400, {'error': 'unknown migration pair'})
                return
            deck = CHALLENGE.cards(pair_id)
            done = {r['card'] for r in CHALLENGE.runs.values() if r['state'] == 'done' and r.get('pair', 'cobol-python') == pair_id}
            self._send_json(200, {'pair': pair_id, 'cards': [{'card': k, 'played': k in done} for k in deck],
                                  'note': 'Each card hides a version of the port. Nothing about it is sent '
                                          'until a run has finished.'})
        elif url.path in ('/api/challenge/status', '/api/challenge/reveal'):
            q = parse_qs(url.query)
            run_id = (q.get('run') or [''])[0]
            if not re.fullmatch(r'[0-9a-f]{12}', run_id):
                self._send_json(400, {'error': 'bad run id'})
            elif url.path.endswith('status'):
                try:
                    since = max(0, int((q.get('since') or ['0'])[0]))
                except ValueError:
                    since = 0
                self._send_json(*CHALLENGE.status(run_id, since))
            else:
                self._send_json(*CHALLENGE.reveal(run_id))
        elif url.path == '/api/counterexample':
            name = (parse_qs(url.query).get('file') or [''])[0]
            body, err = load_counterexample(name)
            self._send_json(200 if body else 404, body or {'error': err})
        elif url.path in READ_ONLY_REPORTS:
            q = parse_qs(url.query)
            code, body = read_only_report(url.path, q)
            download = (q.get('download') or [''])[0] == '1'
            if isinstance(body, str):
                self._send_text(code, body, 'text/html; charset=utf-8',
                                attachment=_report_name(q, 'html') if download else None)
            elif download and code == 200 and url.path == '/api/assurance':
                self._send_text(code, json.dumps(body, indent=2, ensure_ascii=False), 'application/json; charset=utf-8',
                                attachment=_report_name(q, 'json'))
            else:
                self._send_json(code, body)
        else:
            self._send_json(404, {'error': 'not found'})

    def _read_json(self):
        """Return (data, sent_error). Enforces the 64 KB cap."""
        try:
            length = int(self.headers.get('Content-Length', 0))
        except ValueError:
            self._send_json(400, {'error': 'bad Content-Length'})
            return None, True
        if length > MAX_REQUEST_BYTES:
            self._send_json(413, {'error': 'request too large'})
            return None, True
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode('utf-8')), False
        except (ValueError, UnicodeDecodeError) as e:
            self._send_json(400, {'error': f'invalid JSON: {e}'})
            return None, True

    def do_POST(self):
        path = urlparse(self.path).path
        if not self._origin_ok():
            # Drain a small body first. Closing with unread bytes makes Windows
            # reset the socket, so the client may never see the 403.
            try:
                length = int(self.headers.get('Content-Length', 0))
            except ValueError:
                length = 0
            if 0 < length <= MAX_REQUEST_BYTES:
                self.rfile.read(length)
            self._send_json(403, {'error': 'cross-origin request refused'})
            return
        if self._hosted_refused('POST', path):
            try:
                length = int(self.headers.get('Content-Length', 0))
            except ValueError:
                length = 0
            if 0 < length <= MAX_REQUEST_BYTES:
                self.rfile.read(length)
            return
        heavy = HOSTED['on'] and path in ('/api/trace', '/api/casefile')
        if heavy and not _HEAVY_LOCK.acquire(blocking=False):
            self._send_json(409, {'error': 'the server is busy with another run; try again shortly'})
            return
        try:
            self._post(path)
        finally:
            if heavy:
                _HEAVY_LOCK.release()

    def _post(self, path: str) -> None:
        if path == '/api/trace':
            data, sent = self._read_json()
            if sent:
                return
            records, err = validate_records(data)
            if err:
                self._send_json(400, {'error': err})
                return
            try:
                self._send_json(200, trace_records(records))
            except Exception as e:  # noqa: BLE001
                self._send_json(500, {'error': f'trace failed: {type(e).__name__}: {e}'})
            return
        if path == '/api/casefile':
            data, sent = self._read_json()
            if sent:
                return
            records, err = validate_records(data)
            port = data.get('port', 'canonical') if isinstance(data, dict) else 'canonical'
            label = data.get('label') if isinstance(data, dict) else None
            from fuzz.shadow_worker import valid_port
            if not err and not valid_port(port):
                err = 'port must be "canonical" or a catalogue mutant id (M1-M21)'
            if not err and label is not None and not (isinstance(label, str) and CX_NAME.match(label)):
                label = None
            if err:
                self._send_json(400, {'error': err})
                return
            if not _CASE_LOCK.acquire(blocking=False):
                self._send_json(409, {'error': 'a case file is already running'})
                return
            try:
                from fuzz.casefile import build_case_file
                cf = build_case_file(records, port, label)
                cf['session'] = remember_casefile(cf)      # id for Court, Copilot and Assurance; not stored on disk
                self._send_json(200, cf)
            except Exception as e:  # noqa: BLE001
                self._send_json(500, {'error': f'case file failed: {type(e).__name__}: {e}'})
            finally:
                _CASE_LOCK.release()
            return
        if path == '/api/demo':
            data, sent = self._read_json()
            if sent:
                return
            if not _DEMO_LOCK.acquire(blocking=False):
                self._send_json(409, {'error': 'a demonstration is already running'})
                return
            try:
                from fuzz.demo import run_demo
                self._send_json(200, run_demo(seed=2026, max_cases=40, shrink_budget=30))
            except Exception as e:  # noqa: BLE001
                self._send_json(500, {'error': f'demo failed: {type(e).__name__}: {e}'})
            finally:
                _DEMO_LOCK.release()
            return
        if path == '/api/challenge/start':
            data, sent = self._read_json()
            if sent:
                return
            card = data.get('card') if isinstance(data, dict) else None
            pair_id = data.get('pair', 'cobol-python') if isinstance(data, dict) else 'cobol-python'
            if not (isinstance(card, str) and re.fullmatch(r'card-\d{2}', card)):
                self._send_json(400, {'error': 'card must look like "card-07"'})
                return
            if not isinstance(pair_id, str):
                self._send_json(400, {'error': 'pair must be a string'})
                return
            self._send_json(*CHALLENGE.start(card, pair_id))
            return
        if path != '/api/compare':
            self._send_json(404, {'error': 'not found'})
            return

        # Size limit
        length = int(self.headers.get('Content-Length', 0))
        if length > MAX_REQUEST_BYTES:
            self._send_json(413, {'error': 'request too large'})
            return

        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode('utf-8'))
        except (ValueError, UnicodeDecodeError) as e:
            self._send_json(400, {'error': f'invalid JSON: {e}'})
            return

        invoice, err = validate_invoice(data)
        if err:
            self._send_json(400, {'error': err})
            return

        records = build_records(invoice)

        cobol_out,  cobol_err  = run_cobol(records)
        python_out, python_err = run_python(records)

        diff = diff_outputs(cobol_out, python_out)

        self._send_json(200, {
            'mode':        'LIVE LOCAL EXECUTION',
            'cobol': {
                'output': cobol_out,
                'error':  cobol_err,
                'lines':  len(cobol_out),
            },
            'python': {
                'output': python_out,
                'error':  python_err,
                'lines':  len(python_out),
            },
            'diff': diff,
            'records': records,   # raw COBOL-format input, for transparency
        })


# ── Entry point ───────────────────────────────────────────────────────────────

def main(port: int = 7878, host: str = '127.0.0.1', hosted: bool = False) -> None:
    # Local: single-threaded, as before. Hosted: one thread per request so a long case file does
    # not block status polling for other judges (heavy work is still serialised by the locks).
    server = (ThreadingHTTPServer if hosted else HTTPServer)((host, port), SeanceHandler)
    if hosted:
        server.daemon_threads = True
    print(f"REVIVE Séance Engine{' (hosted mode)' if hosted else ''}")
    print(f"Listening on http://{host}:{port}/")
    print(f"COBOL available: {cobol_available()}")
    print(f"Python available: {python_available()}")
    print(f"Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    from fuzz.console import utf8_console
    utf8_console()
    import argparse
    ap = argparse.ArgumentParser(description='REVIVE local server')
    ap.add_argument('port', nargs='?', type=int, default=int(os.environ.get('PORT', 7878)))
    ap.add_argument('--host', default='127.0.0.1')
    ap.add_argument('--hosted', action='store_true',
                    help='public-demo mode: restricted routes, serialised COBOL runs, rate limit')
    ap.add_argument('--allowed-origin', action='append', default=[],
                    help='extra Origin allowed for POSTs in hosted mode (e.g. https://revive.example.app)')
    ap.add_argument('--trust-proxy', action='store_true', help='read the client address from X-Forwarded-For')
    a = ap.parse_args()
    if a.host != '127.0.0.1' and not a.hosted:
        ap.error('binding to a non-loopback address requires --hosted')
    HOSTED.update(on=a.hosted, origins=frozenset(a.allowed_origin), trust_proxy=a.trust_proxy)
    main(a.port, a.host, a.hosted)
