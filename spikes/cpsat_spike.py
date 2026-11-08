"""CP-SAT spike (CA1 task DSGN2 / CHECK1): does the weekly allocation model solve fast enough?

Throwaway experiment on random mock households. Not production code.
Run: .venv/Scripts/python spikes/cpsat_spike.py

Model (per-day planning, decisions.md):
  x[o, m, d] = 1 if task occurrence o goes to member m on day d
  hard: each occurrence assigned exactly once, only on its allowed days,
        pinned occurrences only to their member, no tasks on a member's unavailable days (free time 0)
  soft: overload[m, d] = minutes above free time;
        band deviation = how far each member's minutes are outside the agreed split band
  objective, lexicographic (one solve per level, previous optimum fixed):
        1) total overload  2) total band deviation  3) preference cost (dislike rating × minutes)
"""
import random
import time

from ortools.sat.python import cp_model

DAYS = 7


def mock_household(n_members, n_occ, overloaded, seed):
    rnd = random.Random(seed)
    # free minutes per member per day; some days unavailable
    free = [[0 if rnd.random() < 0.15 else rnd.choice([30, 45, 60, 90, 120]) for _ in range(DAYS)]
            for _ in range(n_members)]
    raw = [rnd.uniform(1, 2) for _ in range(n_members)]
    split = [r / sum(raw) for r in raw]  # agreed shares, e.g. 0.6 / 0.4
    occ = []
    for i in range(n_occ):
        dur = rnd.choice([5, 10, 15, 20, 30, 45, 60])
        if overloaded:
            dur = int(dur * 1.8)
        kind = rnd.random()
        days = [rnd.randrange(DAYS)] if kind < 0.6 else list(range(DAYS))  # fixed day vs any day
        pin = rnd.randrange(n_members) if rnd.random() < 0.1 else None
        # keep it feasible: at least one allowed (member, day) with free time > 0
        if not any(free[m][d] > 0 for d in days for m in ([pin] if pin is not None else range(n_members))):
            days = list(range(DAYS))
            pin = None
        occ.append(dict(dur=dur, days=days, pin=pin))
    dislike = [[rnd.randint(1, 5) for _ in occ] for _ in range(n_members)]
    return free, split, occ, dislike


def solve(free, split, occ, dislike, band=0.05, time_limit=10.0, return_plan=False):
    M = len(free)
    t0 = time.perf_counter()
    model = cp_model.CpModel()
    x = {}
    for o, t in enumerate(occ):
        members = [t["pin"]] if t["pin"] is not None else range(M)
        for m in members:
            for d in t["days"]:
                if free[m][d] > 0:
                    x[o, m, d] = model.new_bool_var(f"x{o}_{m}_{d}")
        model.add_exactly_one(v for (oo, _, _), v in x.items() if oo == o)

    total = sum(t["dur"] for t in occ)
    overload = []
    for m in range(M):
        for d in range(DAYS):
            load = sum(occ[o]["dur"] * v for (o, mm, dd), v in x.items() if mm == m and dd == d)
            ov = model.new_int_var(0, total, f"ov{m}_{d}")
            model.add(ov >= load - free[m][d])
            overload.append(ov)
    dev = []
    for m in range(M):
        mins = sum(occ[o]["dur"] * v for (o, mm, _), v in x.items() if mm == m)
        lo, hi = int((split[m] - band) * total), int((split[m] + band) * total + 0.999)
        under = model.new_int_var(0, total, f"under{m}")
        over = model.new_int_var(0, total, f"over{m}")
        model.add(mins + under >= lo)
        model.add(mins - over <= hi)
        dev += [under, over]
    pref = sum(dislike[m][o] * occ[o]["dur"] * v for (o, m, _), v in x.items())

    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 8
    timings, statuses = [], []
    budgets = [time_limit * f for f in (0.4, 0.3, 0.3)]  # per-level budget, so it doesn't spend all the budget in one level
    have_plan = False
    for level, budget in zip((sum(overload), sum(dev), pref), budgets):
        model.minimize(level)
        solver.parameters.max_time_in_seconds = budget
        s = time.perf_counter()
        st = solver.solve(model)
        timings.append(time.perf_counter() - s)
        statuses.append(solver.status_name(st))
        if st not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            break  # keep the plan from the previous level
        have_plan = True
        best = [k for k, v in x.items() if solver.value(v)]  # plan of the last level that succeeded
        # hint the next level with this plan, and keep this level's value (lexicographic)
        model.clear_hints()
        for v in x.values():
            model.add_hint(v, solver.value(v))
        model.add(level <= int(solver.objective_value))
    r = dict(vars=len(x), build=time.perf_counter() - t0 - sum(timings), phases=timings, status=statuses, plan=have_plan,
             total=time.perf_counter() - t0)
    return (r, best if have_plan else []) if return_plan else r


if __name__ == "__main__":
    print(f"{'members':>7} {'occ':>4} {'overl.':>6} {'vars':>5} {'total s':>8}  phases (overload / band / pref) s  status")
    worst = 0.0
    for n_members in (2, 3, 4):
        for n_occ in (30, 60, 90):
            for overloaded in (False, True):
                for seed in range(3):
                    r = solve(*mock_household(n_members, n_occ, overloaded, seed))
                    worst = max(worst, r["total"])
                    ph = " / ".join(f"{p:.2f}" for p in r["phases"])
                    print(f"{n_members:>7} {n_occ:>4} {str(overloaded):>6} {r['vars']:>5} {r['total']:>8.2f}  {ph:<32}  {','.join(r['status'])}{'' if r['plan'] else '  NO PLAN'}")
    print(f"\nWorst total time: {worst:.2f} s (limit 10 s)")
