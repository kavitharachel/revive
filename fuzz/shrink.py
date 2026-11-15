"""
Deterministic counterexample minimisation.

1. ddmin over whole records (Zeller's delta debugging).
2. Field simplification: replace customer / description text with a fixed
   placeholder, keeping the change only if the failure is preserved.

`failing(records) -> bool` must be deterministic. A run budget bounds cost.
"""
from __future__ import annotations


class Budget:
    def __init__(self, limit: int):
        self.limit, self.used = limit, 0

    def ok(self) -> bool:
        return self.used < self.limit


def ddmin(records: list[str], failing, budget: Budget) -> list[str]:
    def test(rs):
        budget.used += 1
        return failing(rs)

    n = 2
    while len(records) >= 2 and budget.ok():
        chunk = -(-len(records) // n)
        subsets = [records[i:i + chunk] for i in range(0, len(records), chunk)]
        reduced = False
        for s in subsets:
            if budget.ok() and test(s):
                records, n, reduced = s, 2, True
                break
        if not reduced:
            for k in range(len(subsets)):
                comp = [r for j, s in enumerate(subsets) if j != k for r in s]
                if comp and budget.ok() and test(comp):
                    records, n, reduced = comp, max(n - 1, 2), True
                    break
        if not reduced:
            if n >= len(records):
                break
            n = min(len(records), n * 2)
    return records


def simplify_fields(records: list[str], failing, budget: Budget) -> list[str]:
    recs = list(records)
    for i, r in enumerate(recs):
        if not budget.ok():
            break
        if r[:1] == 'H' and len(r) >= 37:
            cand = r[:7] + 'CUSTOMER'.ljust(30) + r[37:]
        elif r[:1] == 'I' and len(r) >= 21:
            cand = r[:1] + 'ITEM'.ljust(20) + r[21:]
        else:
            continue
        if cand == r:
            continue
        trial = recs[:i] + [cand] + recs[i + 1:]
        budget.used += 1
        if failing(trial):
            recs = trial
    return recs


def shrink(records: list[str], failing, limit: int = 150) -> tuple[list[str], int]:
    budget = Budget(limit)
    out = ddmin(list(records), failing, budget)
    out = simplify_fields(out, failing, budget)
    return out, budget.used
