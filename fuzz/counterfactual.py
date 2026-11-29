"""
Counterfactual Replay: prove which approved COBOL behaviour CAUSED a difference.

Spec: .kiro/specs/counterfactual-replay/ (requirements 3.1-3.6).

For one case we already have the real COBOL result. We then run the port and
legacy shadows (fuzz/legacy_switches.py) in the isolated worker and compare
each against COBOL byte for byte:

  NONE_NEEDED     port == COBOL
  PROVEN          a shadow built from approved switches == COBOL; `causal` is
                  the minimal set found by leave-one-out (each one necessary)
  REFUSAL_ONLY    port refused the input (D7/D8) and no shadow reproduced COBOL
  NOT_REPRODUCED  outputs differ and no switch set reproduces COBOL
  SHADOW_INVALID  a switch could not be applied to this port (a mutant changed its
                  patch target), so "not reproduced" cannot be established
  NO_ORACLE       COBOL produced no complete report (e.g. D3, status 46)
  PARTIAL_NOT_REPRODUCED  no complete report; the lines COBOL did write differ
                  from the port and no switch set reproduces them
  PARTIAL_PROVEN  no complete report, but a shadow reproduces every line COBOL
                  wrote before it stopped (prefix match); proves the visible part

Decision logic: engine/replay.py (shared by every migration pair).
Nothing here can mark a case PROVEN without an exact line-for-line match with
a COBOL output produced by a real run.
"""
from __future__ import annotations

from functools import partial

from engine import replay as _engine
from engine.switchset import SwitchSet
from fuzz.legacy_switches import ORDER, SWITCHES, canonical, key  # noqa: F401  (re-exported)
from fuzz.shadow_worker import run_variants

# The decision logic is the shared, language-independent engine (engine/replay.py); this module
# binds it to the COBOL switches and keeps the COBOL-only reading model below.
COBOL_SWITCHES = SwitchSet(SWITCHES)

SWITCH_FOR_RULE = {'D2': 'MERGE_ON_HEADER', 'D4': 'PIC9_8V99_WRAP', 'D4b': 'EDIT_7_DIGITS',
                   'D5': 'STALE_FOOTER', 'D6': 'EDIT_7_DIGITS', 'D7': 'NUMVAL_LENIENT',
                   'D8': 'NUMVAL_LENIENT'}
REJECT_PREFIX = 'RecordFormatError:'
BATCH = 50


def cobol_reads_past_eof(records: list[str]) -> bool:
    """True when COBOL's own reading model hits end of file inside an item block (D3).

    fuzz/explain.py follows the port's reading (it stops a block at the next
    header), so it misses D3 when COBOL first merges a header (D2) and then runs
    out of records. Model of invoice.cob 0000-MAIN / 2000-PROCESS-INVOICE:
    a valid header consumes WS-ITEM-COUNT records of ANY type; reaching EOF
    inside that loop is followed by another READ (line 149) -> status 46.
    Header validity is approximated (blank customer, discount > 100%).
    """
    i, n = 0, len(records)
    while i < n:
        rec = records[i]
        if not rec.startswith('H'):
            i += 1
            continue
        raw_count, raw_disc = rec[37:39].strip(), rec[39:43].strip()
        count = int(raw_count) if raw_count.isdigit() else 0
        valid = bool(rec[7:37].strip()) and not (raw_disc.isdigit() and int(raw_disc) > 10000)
        if not valid:
            i += 1
            continue
        if count > n - (i + 1):  # fewer records left than declared slots
            return True
        i += 1 + count
    return False


def detected_switches(rule_ids) -> tuple[str, ...]:
    return _engine.detected_switches(COBOL_SWITCHES, rule_ids)


def plan_variants(det: tuple[str, ...]) -> list[tuple[str, ...]]:
    return _engine.plan_variants(COBOL_SWITCHES, det)


def _rules_of(switches, detected_rules) -> list[str]:
    return COBOL_SWITCHES.rules_of(switches, detected_rules)


def decide(cobol_res: dict, res: dict) -> dict:
    return _engine.decide(COBOL_SWITCHES, cobol_res, res)


def replay_cases(cases: list[dict], port: str = 'canonical', timeout: int = 120) -> list[dict]:
    return _engine.replay_cases(COBOL_SWITCHES, run_variants, cases, port=port, timeout=timeout)


_prefix = _engine._prefix
_same = _engine._same
