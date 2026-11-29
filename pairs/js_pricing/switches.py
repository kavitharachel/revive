"""
Legacy switches for the js-python pair: each re-creates ONE behaviour of the legacy JavaScript
inside an in-memory shadow of pairs/js_pricing/python/pricing.py. Credited as a cause only on a
byte-exact match with the real Node.js output (engine/replay.py).

  FLOAT_MONEY    J1  IEEE-754 doubles (Python floats are the same binary64) and
                     Math.round(x * 100) / 100, emulated exactly: Math.round = floor, +1 if the
                     fraction is >= 0.5.
  LEX_SORT       J2  Array.prototype.sort() with no comparator compares strings: the "largest"
                     line is the lexicographically last formatted total.
  PARSE_LENIENT  J3  parseInt / parseFloat accept a numeric prefix ('12abc' -> 12, ' 7' -> 7,
                     '1e3' -> 1000 for parseFloat). APPROXIMATION: inputs with no numeric prefix
                     give NaN in JavaScript; the shadow refuses them instead, so such cases can
                     never be proven (like NUMVAL_LENIENT on the COBOL side).
"""
from __future__ import annotations

SWITCHES: dict[str, dict] = {
    'FLOAT_MONEY': dict(
        rules=['J1'],
        title='Money in binary floating point, rounded with Math.round(x * 100) / 100',
        legacy='pricing.js:20-22 (round2), 39-44, 61-64',
        patches=[
            ('def _to_num(text: str):\n    return Decimal(text)\n',
             'def _to_num(text: str):\n    return float(text)  # LEGACY J1\n'),
            ('def _round2(x):\n    return x.quantize(CENT, rounding=ROUND_HALF_UP)\n',
             'def _round2(x):  # LEGACY J1: Math.round(x * 100) / 100 on doubles\n'
             '    v = x * 100\n'
             '    r = __import__("math").floor(v)\n'
             '    if v - r >= 0.5:\n'
             '        r += 1\n'
             '    return r / 100\n'),
            ('FREE_SHIP_MIN = Decimal("50")\nSHIP_FEE = Decimal("4.99")\n',
             'FREE_SHIP_MIN = 50  # LEGACY J1\nSHIP_FEE = 4.99\n'),
            ('ZERO = Decimal("0")\n', 'ZERO = 0  # LEGACY J1\n'),
        ],
    ),
    'LEX_SORT': dict(
        rules=['J2'],
        title='TOP LINE taken from a default (lexicographic) sort of the formatted totals',
        legacy='pricing.js:45-46, 52 (totals.sort(); totals[totals.length - 1])',
        patches=[(
            'def _top(totals) -> str:\n    return _fmt(max(totals))\n',
            'def _top(totals) -> str:\n    return sorted(_fmt(t) for t in totals)[-1]  # LEGACY J2\n',
        )],
    ),
    'PARSE_LENIENT': dict(
        rules=['J3'],
        title='parseInt / parseFloat accept any numeric prefix (approximation: NaN cases are refused)',
        legacy='pricing.js:62-63, 66-67',
        patches=[
            ('def _check_int(text: str, field: str, n: int) -> str:\n    if not _INT.fullmatch(text):\n',
             'def _check_int(text: str, field: str, n: int) -> str:\n'
             '    _m = re.match(r"[+-]?[0-9]+", text.lstrip())  # LEGACY J3: parseInt prefix\n'
             '    if _m:\n'
             '        return _m.group(0)\n'
             '    if not _INT.fullmatch(text):\n'),
            ('def _check_num(text: str, field: str, n: int, pattern) -> str:\n    if not pattern.fullmatch(text):\n',
             'def _check_num(text: str, field: str, n: int, pattern) -> str:\n'
             '    _m = re.match(r"[+-]?([0-9]+\\.?[0-9]*|\\.[0-9]+)([eE][+-]?[0-9]+)?", text.lstrip())  # LEGACY J3\n'
             '    if _m:\n'
             '        return _m.group(0)\n'
             '    if not pattern.fullmatch(text):\n'),
        ],
    ),
}
