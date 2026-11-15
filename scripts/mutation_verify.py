"""Independent mutation verification script."""
import sys, importlib, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'python'))
from decimal import Decimal, ROUND_HALF_EVEN, ROUND_HALF_UP
import invoice as inv

CENT = inv.CENT

def load(path):
    with open(path, encoding='ascii', errors='replace') as f:
        return [l.rstrip('\r\n') for l in f]

ROOT = os.path.join(os.path.dirname(__file__), '..')
basic   = load(os.path.join(ROOT, 'cobol', 'testdata', 'input_basic.dat'))
rounding = load(os.path.join(ROOT, 'cobol', 'testdata', 'input_rounding.dat'))

results = []

# ── M1: HALF_EVEN instead of HALF_UP ──────────────────────────────────────────
inv = importlib.reload(inv)
out_ok = inv.process(rounding)
inv._round = lambda v: v.quantize(CENT, rounding=ROUND_HALF_EVEN)
out_m1 = inv.process(rounding)
diff = sum(1 for a, b in zip(out_ok, out_m1) if a != b)
results.append(('M1', 'HALF_EVEN vs HALF_UP', diff, 'rounding'))
for i, (a, b) in enumerate(zip(out_ok, out_m1)):
    if a != b:
        print(f'  M1 line {i}: OK=[{a}]')
        print(f'           MUT=[{b}]')

# ── M2: discount subtracted twice ─────────────────────────────────────────────
inv = importlib.reload(inv)
out_ok2 = inv.process(basic)
orig = inv.compute_totals
def m2(sub, dr, tr):
    da, ds, ta, tot = orig(sub, dr, tr)
    ds2 = inv._round(sub - da - da)
    ta2 = inv._round(ds2 * tr / Decimal(100))
    tot2 = ds2 + ta2
    return da, ds2, ta2, tot2
inv.compute_totals = m2
out_m2 = inv.process(basic)
diff2 = sum(1 for a, b in zip(out_ok2, out_m2) if a != b)
results.append(('M2', 'double discount', diff2, 'basic'))

# ── M3: tax on gross subtotal ─────────────────────────────────────────────────
inv = importlib.reload(inv)
out_ok3 = inv.process(basic)
orig3 = inv.compute_totals
def m3(sub, dr, tr):
    da, ds, ta, tot = orig3(sub, dr, tr)
    ta3 = inv._round(sub * tr / Decimal(100))
    tot3 = ds + ta3
    return da, ds, ta3, tot3
inv.compute_totals = m3
out_m3 = inv.process(basic)
diff3 = sum(1 for a, b in zip(out_ok3, out_m3) if a != b)
results.append(('M3', 'tax on gross subtotal', diff3, 'basic'))

# ── M4: total omits tax ────────────────────────────────────────────────────────
inv = importlib.reload(inv)
out_ok4 = inv.process(basic)
orig4 = inv.compute_totals
def m4(sub, dr, tr):
    da, ds, ta, tot = orig4(sub, dr, tr)
    return da, ds, ta, ds   # bug: total = disc_subtotal, no tax
inv.compute_totals = m4
out_m4 = inv.process(basic)
diff4 = sum(1 for a, b in zip(out_ok4, out_m4) if a != b)
results.append(('M4', 'total omits tax', diff4, 'basic'))

# ── M5: rate not divided by 100 ───────────────────────────────────────────────
inv = importlib.reload(inv)
out_ok5 = inv.process(basic)
orig5 = inv.compute_totals
def m5(sub, dr, tr):
    da = inv._round(sub * dr)         # bug: no /100
    ds = inv._round(sub - da)
    ta = inv._round(ds * tr / Decimal(100))
    tot = ds + ta
    return da, ds, ta, tot
inv.compute_totals = m5
out_m5 = inv.process(basic)
diff5 = sum(1 for a, b in zip(out_ok5, out_m5) if a != b)
results.append(('M5', 'rate not /100', diff5, 'basic'))

# ── Report ────────────────────────────────────────────────────────────────────
print()
print("Mutation verification results:")
print(f"{'ID':<4} {'Description':<25} {'Scenario':<10} {'Lines differ':<14} {'Result'}")
print("-" * 70)
all_caught = True
for mid, desc, diffs, scenario in results:
    status = "CAUGHT" if diffs > 0 else "SURVIVED *** FAIL ***"
    if diffs == 0:
        all_caught = False
    print(f"{mid:<4} {desc:<25} {scenario:<10} {diffs:<14} {status}")

print()
print("All 5 mutations caught:" if all_caught else "WARNING: mutation(s) survived!")
