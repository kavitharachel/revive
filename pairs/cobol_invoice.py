"""
COBOL -> Python migration pair: cobol/invoice.cob (real GnuCOBOL binary) -> python/invoice.py.

Adapter only: every COBOL-specific piece already lives in fuzz/ (oracle, record generator,
PIC/edit-mask boundary miner, rule detector D1-D9, report parser, legacy switches, mutant
catalogue, case-file assembly) and is reused unchanged. The forensic logic is the shared engine.
"""
from __future__ import annotations

import os

from engine.challenge import fix_base as _fix_base
from engine.pairs import Pair
from engine.switchset import SwitchSet

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))


class CobolInvoicePair(Pair):
    id = 'cobol-python'
    title = 'COBOL invoice batch -> Python'
    source_lang, target_lang = 'COBOL', 'Python'
    source_file, port_file = 'cobol/invoice.cob', 'python/invoice.py'
    default_plan = {'n_random': 30, 'n_boundary': 26, 'n_ties': 24, 'n_sweep': 72, 'n_struct': 40}

    def __init__(self):
        from fuzz.legacy_switches import SWITCHES
        self.switches = SwitchSet(SWITCHES)
        self._ledger = None

    # ledger / ports ------------------------------------------------------------------
    def ledger(self):
        if self._ledger is None:
            from fuzz.ledger import load
            self._ledger = load()
        return self._ledger

    @property
    def mutants(self):
        from mutations.catalog import MUTANTS
        from fuzz.challenge import EQUIVALENT
        return [{**m, 'equivalent': m['id'] in EQUIVALENT} for m in MUTANTS]

    def valid_port(self, port):
        from fuzz.shadow_worker import valid_port
        return valid_port(port)

    def port_source(self, port):
        from fuzz.shadow_worker import port_source
        return port_source(port)

    def fix_base(self, port):
        return _fix_base(self.switches, self.ledger(), port)

    def origin_source(self):
        with open(os.path.join(ROOT, 'python', 'invoice.py'), encoding='utf-8') as f:
            return f.read()

    # execution -------------------------------------------------------------------------
    def oracle(self):
        from fuzz.oracle import CobolOracle
        return CobolOracle()

    def run_port(self, port):
        from fuzz.challenge import make_runner
        return make_runner(port)

    # search ----------------------------------------------------------------------------
    def schedule(self, seed, **plan):
        from fuzz.discover import schedule
        return schedule(seed, **plan)

    def golden(self, scenario):
        with open(os.path.join(ROOT, 'golden', f'output_{scenario}.txt'), encoding='ascii') as f:
            return [ln.rstrip('\r\n') for ln in f]

    def rules_of(self, records, port_lines):
        from fuzz.discover import rules_of
        return rules_of(records, port_lines)

    def classify(self, src, port):
        from fuzz.compare import classify
        return classify(src, port)

    @property
    def simplifiers(self):
        from fuzz.discover import simplify_numbers
        from fuzz.shrink import simplify_fields
        return [simplify_fields, simplify_numbers]

    def build_case_file(self, records, port, label=None):
        from fuzz.casefile import build_case_file
        return build_case_file(records, port, label)

    @property
    def port_file_abs(self):
        return os.path.join(ROOT, self.port_file)


PAIR = CobolInvoicePair()
