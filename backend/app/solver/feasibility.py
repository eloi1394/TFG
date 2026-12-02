"""Check run before CP-SAT (CA2 section 2.5.2): finds the weeks for which no plan can exist, and says why.

Only the hard rules can make a week infeasible. Free time above 0 can always be exceeded (overload), so an
occurrence is impossible only if nobody allowed to do it (its pinned member, or anyone) is available on
any of its days.
"""
from __future__ import annotations

from .data import DAY_NAMES, PlanInput, Problem


class FeasibilityCheck:
    @staticmethod
    def check(plan_input: PlanInput) -> list[Problem]:
        members = {m.id: m for m in plan_input.members}
        problems: list[Problem] = []
        for o in plan_input.occurrences:
            who = [members[o.pinned_to]] if o.pinned_to is not None else list(members.values())
            if any(m.free_min[d] > 0 for m in who for d in o.days):
                continue
            days = "/".join(DAY_NAMES[d] for d in sorted(o.days))
            if o.pinned_to is not None:
                reason = f"pinned to member {o.pinned_to!r}, who is unavailable on {days}"
            else:
                reason = f"no member is available on {days}"
            problem = Problem(task_id=o.task_id, reason=reason, days=tuple(sorted(o.days)), pinned_to=o.pinned_to)
            if problem not in problems:  # an each_day task gives one occurrence per day: report each reason once
                problems.append(problem)
        return problems
