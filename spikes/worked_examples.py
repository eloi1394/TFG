"""Check the three worked examples of CA2 §2.5.2 (feasible / overloaded / infeasible) with the spike model.

Run: .venv/Scripts/python spikes/worked_examples.py
Household: A (share 60 %) and B (40 %), tolerance ± 5 %. Days 0 = Mon ... 6 = Sun.
"""
from ortools.sat.python import cp_model

from cpsat_spike import solve

DAYS = range(7)
ALL = list(DAYS)
NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
SPLIT = [0.60, 0.40]


def tasks(shop_days=(5, 6), shop_pin=None):
    occ = []
    occ += [dict(name="Cooking", dur=30, days=[d], pin=None) for d in DAYS]       # each day
    occ += [dict(name="Dishes", dur=15, days=[d], pin=None) for d in DAYS]        # each day
    occ += [dict(name="Laundry", dur=45, days=ALL, pin=None)]                      # once, any day
    occ += [dict(name="Weekly shop", dur=60, days=list(shop_days), pin=shop_pin)]  # once, Sat or Sun
    return occ


def precheck(free, occ):
    """Feasibility check: an occurrence needs at least one (member, day) where the member is available."""
    problems = []
    for t in occ:
        members = [t["pin"]] if t["pin"] is not None else range(len(free))
        if not any(free[m][d] > 0 for m in members for d in t["days"]):
            who = f"pinned to {'AB'[t['pin']]}" if t["pin"] is not None else "nobody"
            days = "/".join(NAMES[d] for d in t["days"])
            problems.append(f"{t['name']} ({days}, {who}): no available member on its days")
    return problems


def run(title, free, occ):
    print(f"\n=== {title}")
    print("free A:", free[0], " free B:", free[1], " total tasks:", sum(t["dur"] for t in occ), "min")
    problems = precheck(free, occ)
    if problems:
        print("INFEASIBLE ->", *problems, sep="\n  ")
        return
    dislike = [[3] * len(occ) for _ in free]   # no preferences in these examples
    r, plan = solve(free, SPLIT, occ, dislike, return_plan=True)
    total = sum(t["dur"] for t in occ)
    for m in range(len(free)):
        mins = sum(occ[o]["dur"] for (o, mm, d) in plan if mm == m)
        over = {NAMES[d]: sum(occ[o]["dur"] for (o, mm, dd) in plan if mm == m and dd == d) - free[m][d] for d in DAYS}
        over = {k: v for k, v in over.items() if v > 0}
        print(f"  {'AB'[m]}: {mins} min = {100 * mins / total:.1f} %  (target {SPLIT[m]:.0%} ± 5)  overload: {over or 'none'}")
    print("  status:", r["status"], f" time {r['total']:.2f} s")


A = [60, 60, 60, 60, 60, 120, 120]
B = [30, 30, 30, 30, 30, 0, 120]          # B unavailable on Saturday
run("Example 1: feasible", [A, B], tasks())
A_trip = [0, 0, 0, 60, 60, 120, 120]      # A away Mon-Wed
run("Example 2: overloaded (A away Mon-Wed)", [A_trip, B], tasks())
run("Example 3: infeasible (shop on Saturday, pinned to B)", [A, B], tasks(shop_days=(5,), shop_pin=1))
