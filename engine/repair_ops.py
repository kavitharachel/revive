"""
Generic repair operators for a Python port (spec: copilot-court-repair R3.2, R3.5).

Each operator makes ONE small edit on ONE suspicious line and keeps every other byte of the source.
The catalogue is generic program-repair practice (operator swaps, off-by-one constants, dropped or
wrapped operands, statement deletion). It knows nothing about the mutant catalogue, the card table
or any pair: this module imports only the standard library (enforced by tests/test_repair.py).

  candidates(source, lines) -> iterator of {'op', 'line', 'old', 'new', 'source'}
"""
from __future__ import annotations

import ast
import io
import tokenize

CMP_SWAP = {'<': '<=', '<=': '<', '>': '>=', '>=': '>', '==': '!=', '!=': '=='}
ARITH_SWAP = {'+': '-', '-': '+', '*': '/', '/': '*'}
KW_SWAP = {'break': 'continue', 'continue': 'break', 'and': 'or', 'or': 'and'}
MAX_NAME_SWAPS = 6


def _replace(lines: list[str], row: int, c0: int, c1: int, text: str) -> str:
    """Replace characters [c0, c1) of 1-based line `row` (character offsets)."""
    out = list(lines)
    ln = out[row - 1]
    out[row - 1] = ln[:c0] + text + ln[c1:]
    return ''.join(out)


def _chars(line: str, byte_col: int) -> int:
    return len(line.encode('utf-8')[:byte_col].decode('utf-8', 'ignore'))


def _tokens(source: str):
    try:
        return list(tokenize.generate_tokens(io.StringIO(source).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return []


def _round_names(source: str) -> list[str]:
    names = {t.string for t in _tokens(source) if t.type == tokenize.NAME and t.string.startswith('ROUND_')}
    return sorted(names)


def _assigned_names(tree) -> dict[int, set[str]]:
    """line -> names assigned anywhere in the function that contains the line (module for top level)."""
    scopes = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    by_line: dict[int, set[str]] = {}
    for fn in scopes:
        names = {t.id for n in ast.walk(fn) for t in ([n.target] if isinstance(n, (ast.AugAssign, ast.AnnAssign))
                                                      else getattr(n, 'targets', []))
                 if isinstance(t, ast.Name)}
        names |= {a.arg for a in fn.args.args}
        for ln in range(fn.lineno, (fn.end_lineno or fn.lineno) + 1):
            by_line[ln] = names
    return by_line


def _helpers(tree) -> list[str]:
    """Module-level one-argument functions whose name starts with '_' (local helpers such as _round)."""
    return sorted(n.name for n in tree.body if isinstance(n, ast.FunctionDef) and len(n.args.args) == 1
                  and n.name.startswith('_'))


def token_ops(source: str, line: int):
    lines = source.splitlines(keepends=True)
    toks = [t for t in _tokens(source) if t.start[0] == line and t.end[0] == line]
    rounds = _round_names(source)
    sig = [t for t in toks if t.type not in (tokenize.INDENT, tokenize.DEDENT, tokenize.NL, tokenize.NEWLINE,
                                             tokenize.COMMENT)]
    simple_assign = len(sig) > 2 and sig[0].type == tokenize.NAME and sig[1].string == '='
    for t in toks:
        (r, c0), (_, c1), s = t.start, t.end, t.string
        if t.type == tokenize.OP and s in CMP_SWAP:
            yield 'CMP_SWAP', s, CMP_SWAP[s], _replace(lines, r, c0, c1, CMP_SWAP[s])
        if t.type == tokenize.OP and s in ARITH_SWAP:
            yield 'ARITH_SWAP', s, ARITH_SWAP[s], _replace(lines, r, c0, c1, ARITH_SWAP[s])
        if simple_assign and t is sig[1]:
            yield 'ASSIGN_TO_AUG', '=', '+=', _replace(lines, r, c0, c1, '+=')
        if t.type == tokenize.OP and s in ('+=', '-='):
            yield 'AUG_TO_ASSIGN', s, '=', _replace(lines, r, c0, c1, '=')
        if t.type == tokenize.NAME and s in KW_SWAP:
            yield 'KW_SWAP', s, KW_SWAP[s], _replace(lines, r, c0, c1, KW_SWAP[s])
        if t.type == tokenize.NAME and s.startswith('ROUND_'):
            for alt in rounds:
                if alt != s:
                    yield 'ROUNDING_SWAP', s, alt, _replace(lines, r, c0, c1, alt)
        if t.type == tokenize.NUMBER and s.isdigit():
            n = int(s)
            for alt in dict.fromkeys([n + 1, n - 1, n * 10, n // 10]):
                if alt >= 0 and alt != n:
                    yield 'CONST_TWEAK', s, str(alt), _replace(lines, r, c0, c1, str(alt))
        if t.type == tokenize.STRING:
            # numeric literals written as strings, e.g. Decimal("999999.99"): nudge the last digit by one
            body = s.strip('"\'')
            if body.replace('.', '', 1).isdigit() and len(s) - len(body) == 2:
                for delta in (1, -1):
                    d = int(body[-1]) + delta
                    if 0 <= d <= 9:
                        new = s[0] + body[:-1] + str(d) + s[-1]
                        yield 'CONST_TWEAK', s, new, _replace(lines, r, c0, c1, new)


def ast_ops(source: str, tree, line: int, assigned: dict[int, set[str]], helpers: list[str]):
    lines = source.splitlines(keepends=True)

    def seg(n):
        return ast.get_source_segment(source, n)

    def repl(n, text):
        if n.lineno != line or n.end_lineno != line:
            return None
        ln = lines[line - 1]
        return _replace(lines, line, _chars(ln, n.col_offset), _chars(ln, n.end_col_offset), text)

    for n in ast.walk(tree):
        if getattr(n, 'lineno', None) != line:
            continue
        if isinstance(n, ast.BinOp):
            for keep in (n.left, n.right):
                t = seg(keep)
                new = repl(n, t) if t else None
                if new:
                    yield 'DROP_OPERAND', seg(n), t, new
        if isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Slice):
            t = seg(n.value)
            new = repl(n, t) if t else None
            if new:
                yield 'UNWRAP_SLICE', seg(n), t, new
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in helpers and len(n.args) == 1:
            t = seg(n.args[0])
            new = repl(n, t) if t else None
            if new:
                yield 'UNWRAP_CALL', seg(n), t, new
        if isinstance(n, ast.Assign) and not isinstance(n.value, ast.Call) and isinstance(n.value, ast.BinOp):
            t = seg(n.value)
            for h in helpers:
                new = repl(n.value, f'{h}({t})') if t else None
                if new:
                    yield 'WRAP_CALL', t, f'{h}({t})', new
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
            pool = sorted(assigned.get(line, set()) - {n.id})
            for alt in pool[:MAX_NAME_SWAPS] if n.id in assigned.get(line, set()) else []:
                new = repl(n, alt)
                if new:
                    yield 'NAME_SWAP', n.id, alt, new
        if isinstance(n, (ast.AugAssign, ast.Expr, ast.Assign)) and n.lineno == n.end_lineno:
            ln = lines[line - 1]
            indent = ln[:len(ln) - len(ln.lstrip())]
            yield 'DELETE_STMT', ln.strip(), 'pass', ''.join(lines[:line - 1] + [indent + 'pass\n'] + lines[line:])


def candidates(source: str, ranked_lines: list[int]):
    """Every single-edit candidate on the given lines, in rank order; duplicates and non-parsing
    sources are skipped."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return
    assigned, helpers = _assigned_names(tree), _helpers(tree)
    seen = {source}
    for line in ranked_lines:
        for gen in (token_ops(source, line), ast_ops(source, tree, line, assigned, helpers)):
            for op, old, new, src in gen:
                if src in seen:
                    continue
                seen.add(src)
                try:
                    ast.parse(src)
                except SyntaxError:
                    continue
                yield {'op': op, 'line': line, 'old': old, 'new': new, 'source': src}
