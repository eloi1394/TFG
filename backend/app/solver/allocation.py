"""Weekly allocation with OR-Tools CP-SAT (CA2 section 2.5.1). Ported from project/spikes/cpsat_spike.py.

x[o, m, d] = 1 if occurrence o goes to member m on day d. A variable only exists where it is allowed
(an allowed day, the pinned member if any, free time > 0), which enforces the hard rules by itself.

Objective levels, solved one after the other; each keeps the previous level's best value as a constraint:
  1. total overload (minutes above free time)
  2. distance from the split band + uneven sharing of the overload (O4: overload shared by the split)
  3. preference cost (Should)
"""
from __future__ import annotations

import math
import time
from collections import defaultdict

from ortools.sat.python import cp_model

from .data import DAYS, Assignment, MemberInput, PlanInput, PlanResult, Problem, SolveStatus
from .feasibility import FeasibilityCheck

DISLIKE_SCALE = 10  # CP-SAT needs integer coefficients: dislike costs are kept to one decimal


class AllocationSolver:
    def __init__(self, budgets_s: tuple[float, float, float] = (4.0, 3.0, 3.0), num_workers: int = 8):
        self.budgets_s = budgets_s  # one budget per level: a slow level can't use up the time of the next ones
        self.num_workers = num_workers

    def solve(self, plan_input: PlanInput) -> PlanResult:
        t0 = time.perf_counter()
        plan_input.validate()

        problems = FeasibilityCheck.check(plan_input)
        if problems:
            return PlanResult(SolveStatus.INFEASIBLE, problems=tuple(problems), solve_ms=_ms_since(t0))

        model, x, levels = self._build_model(plan_input)
        solver = cp_model.CpSolver()
        solver.parameters.num_workers = self.num_workers

        plan: list[tuple[int, int, int]] | None = None
        all_optimal = True
        for level, budget in zip(levels, self.budgets_s):
            if isinstance(level, int):
                continue  # constant objective (empty week, no ratings): nothing to optimise at this level
            model.minimize(level)
            solver.parameters.max_time_in_seconds = budget
            status = solver.solve(model)
            if status == cp_model.INFEASIBLE and plan is None:
                # The pre-check catches every case today; with chained steps (Should) CP-SAT can find more.
                return PlanResult(SolveStatus.INFEASIBLE, solve_ms=_ms_since(t0), problems=(
                    Problem(None, "no plan respects the hard rules (pins, allowed days, unavailable days)"),))
            if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
                all_optimal = False
                break  # keep the plan of the previous level
            all_optimal &= status == cp_model.OPTIMAL
            plan = [key for key, var in x.items() if solver.value(var)]
            # next level: start from this plan and don't make this level worse
            model.clear_hints()
            for var in x.values():
                model.add_hint(var, solver.value(var))
            model.add(level <= round(solver.objective_value))

        if plan is None:
            return PlanResult(SolveStatus.NO_SOLUTION, solve_ms=_ms_since(t0))
        status = SolveStatus.OPTIMAL if all_optimal else SolveStatus.FEASIBLE
        return _result(plan_input, plan, status, _ms_since(t0))

    @staticmethod
    def _build_model(plan_input: PlanInput):
        members, occ = plan_input.members, plan_input.occurrences
        index = {m.id: i for i, m in enumerate(members)}
        model = cp_model.CpModel()

        x: dict[tuple[int, int, int], cp_model.IntVar] = {}
        for o, t in enumerate(occ):
            allowed = [index[t.pinned_to]] if t.pinned_to is not None else range(len(members))
            for m in allowed:
                for d in set(t.days):
                    if members[m].free_min[d] > 0:
                        x[o, m, d] = model.new_bool_var(f"x{o}_{m}_{d}")
            model.add_exactly_one(var for (oo, _, _), var in x.items() if oo == o)

        def minutes(m: int, d: int | None = None):
            return sum(occ[o].duration_min * var for (o, mm, dd), var in x.items()
                       if mm == m and (d is None or dd == d))

        total = sum(t.duration_min for t in occ)

        # level 1: overload per member and day
        overload_by_member = []
        for m, member in enumerate(members):
            days = []
            for d in range(DAYS):
                ov = model.new_int_var(0, total, f"ov{m}_{d}")
                model.add(ov >= minutes(m, d) - member.free_min[d])
                days.append(ov)
            overload_by_member.append(sum(days))
        total_overload = sum(overload_by_member)

        # level 2a: distance from the split band, in minutes
        band_dev = []
        for m, member in enumerate(members):
            lo, hi = split_band(member, plan_input.tolerance_pct, total)
            under = model.new_int_var(0, total, f"under{m}")
            over = model.new_int_var(0, total, f"over{m}")
            model.add(minutes(m) + under >= lo)
            model.add(minutes(m) - over <= hi)
            band_dev += [under, over]

        # level 2b: each member's overload should be close to share × total overload. In hundredths of a
        # minute (100 × ov_m vs share_pct × total), so one minute here weighs the same as one minute of 2a.
        share_dev = []
        for m, member in enumerate(members):
            dev = model.new_int_var(0, 100 * total, f"ovshare{m}")
            model.add_abs_equality(dev, 100 * overload_by_member[m] - member.share_pct * total_overload)
            share_dev.append(dev)
        fairness = 100 * sum(band_dev) + sum(share_dev)

        # level 3: preference cost (normalised dislike × minutes)
        preference = sum(round(DISLIKE_SCALE * members[m].dislike.get(occ[o].task_id, 0)) * occ[o].duration_min * var
                         for (o, m, _), var in x.items())

        return model, x, (total_overload, fairness, preference)


def _result(plan_input: PlanInput, plan, status: SolveStatus, solve_ms: int) -> PlanResult:
    members = plan_input.members
    return summarize(plan_input, [Assignment(o, members[m].id, d) for o, m, d in plan], status, solve_ms)


def summarize(plan_input: PlanInput, assignments, status: SolveStatus, solve_ms: int = 0) -> PlanResult:
    """The figures of a plan: minutes per member, overload per member and day, distance from the band.
    Used on a fresh solver result, and on a plan read back from the database (results are calculated,
    not stored: CA2 section 2.3.5)."""
    members, occ = plan_input.members, plan_input.occurrences
    total = sum(t.duration_min for t in occ)
    per_day = defaultdict(int)
    for a in assignments:
        per_day[a.member_id, a.day] += occ[a.occurrence].duration_min

    minutes, overload, band = {}, {}, {}
    for member in members:
        mins = sum(per_day[member.id, d] for d in range(DAYS))
        minutes[member.id] = mins
        overload[member.id] = {d: per_day[member.id, d] - member.free_min[d] for d in range(DAYS)
                               if per_day[member.id, d] > member.free_min[d]}
        lo, hi = split_band(member, plan_input.tolerance_pct, total)
        band[member.id] = mins - hi if mins > hi else mins - lo if mins < lo else 0

    ordered = tuple(sorted(assignments, key=lambda a: (a.occurrence, a.day)))
    return PlanResult(status, ordered, minutes, overload, band, solve_ms=solve_ms)


def split_band(member: MemberInput, tolerance_pct: int, total_min: int) -> tuple[int, int]:
    """Minutes the member should get: (share ± tolerance) × the week's minutes, moved by the carry-over.
    Rounded outwards, so a member exactly on the edge of the band counts as inside it. Kept within
    0..total_min: a large carry-over can't ask for more minutes than the week has (that would make the model
    unsolvable instead of just unfair)."""
    lo = math.floor((member.share_pct - tolerance_pct) * total_min / 100) + member.adjustment_min
    hi = math.ceil((member.share_pct + tolerance_pct) * total_min / 100) + member.adjustment_min
    return min(max(0, lo), total_min), min(max(0, hi), total_min)


def _ms_since(t0: float) -> int:
    return round((time.perf_counter() - t0) * 1000)
