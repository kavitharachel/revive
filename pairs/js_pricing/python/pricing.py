"""
Python port of pairs/js_pricing/legacy/pricing.js (ShopCart order pricing batch).

Declared corrections (pairs/js_pricing/ledger.json):
  J1  money in exact decimal with HALF_UP to the cent (legacy: binary floating point, Math.round)
  J2  TOP LINE is the numerically largest line total (legacy: default lexicographic sort)
  J3  malformed or missing numeric fields are refused with RecordFormatError
      (legacy: parseInt/parseFloat take any numeric prefix, or produce NaN)
  J7  a line before any order is refused (legacy: TypeError, no report at all)
Preserved legacy rules: free shipping at subtotal >= 50.00 (J4), coupon capped at 30 % (J5),
an order without lines prints NO ITEMS and is not counted (J6).

process(records) -> list of report lines (same shape as the legacy program).
"""
from __future__ import annotations

import re
from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")
FREE_SHIP_MIN = Decimal("50")
SHIP_FEE = Decimal("4.99")
MAX_COUPON = 30
ZERO = Decimal("0")

_INT = re.compile(r"[0-9]{1,6}")
_MONEY = re.compile(r"[0-9]{1,7}(\.[0-9]{1,2})?")
_RATE = re.compile(r"[0-9]{1,2}(\.[0-9]{1,3})?")


class RecordFormatError(ValueError):
    """A record breaks the input contract and is refused (declared correction J3/J7)."""


def _check_int(text: str, field: str, n: int) -> str:
    if not _INT.fullmatch(text):
        raise RecordFormatError(f"record {n}: field {field}={text!r} is not a whole number")
    return text


def _check_num(text: str, field: str, n: int, pattern) -> str:
    if not pattern.fullmatch(text):
        raise RecordFormatError(f"record {n}: field {field}={text!r} is not a valid amount")
    return text


def _to_num(text: str):
    return Decimal(text)


def _round2(x):
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


def _fmt(x) -> str:
    return f"{x:.2f}"


def _top(totals) -> str:
    return _fmt(max(totals))


def _fields(rec: str, need: int, n: int) -> list[str]:
    f = rec.split(",")
    if len(f) < need:
        raise RecordFormatError(f"record {n}: expected {need} fields, got {len(f)}")
    return f


def process(records: list[str]) -> list[str]:
    out: list[str] = []
    order = None
    count = 0
    grand = ZERO

    def flush():
        nonlocal order, count, grand
        if order is None:
            return
        if not order["items"]:
            out.append("  NO ITEMS")
            order = None
            return
        subtotal = order["subtotal"]
        coupon = MAX_COUPON if order["coupon"] > MAX_COUPON else order["coupon"]
        disc = _round2(subtotal * coupon / 100)
        ship = ZERO if subtotal >= FREE_SHIP_MIN else SHIP_FEE
        taxable = subtotal - disc + ship
        tax = _round2(taxable * order["tax"] / 100)
        total = _round2(taxable + tax)
        out.append("  SUBTOTAL " + _fmt(subtotal))
        out.append("  DISCOUNT " + _fmt(disc))
        out.append("  SHIPPING " + _fmt(ship))
        out.append("  TAX " + _fmt(tax))
        out.append("  TOTAL " + _fmt(total))
        out.append("  TOP LINE " + _top(order["items"]))
        count += 1
        grand = grand + total
        order = None

    for n, rec in enumerate(records, start=1):
        kind = rec.split(",")[0]
        if kind == "O":
            f = _fields(rec, 5, n)
            flush()
            order = {"coupon": int(_check_int(f[3], "coupon", n)),
                     "tax": _to_num(_check_num(f[4], "tax", n, _RATE)),
                     "items": [], "subtotal": ZERO}
            out.append("ORDER " + f[1] + " " + f[2])
        elif kind == "L":
            f = _fields(rec, 4, n)
            if order is None:
                raise RecordFormatError(f"record {n}: line before any order")
            qty = int(_check_int(f[2], "quantity", n))
            price = _to_num(_check_num(f[3], "price", n, _MONEY))
            line = _round2(qty * price)
            order["items"].append(line)
            order["subtotal"] = order["subtotal"] + line
            out.append("  " + f[1] + " x" + str(qty) + " @ " + _fmt(price) + " = " + _fmt(line))
    flush()
    out.append("SUMMARY ORDERS " + str(count) + " GRAND " + _fmt(grand))
    return out
