"""Shared helpers for the solver tests."""
from collections import Counter

from app.solver import AllocationSolver, PlanInput, PlanResult


def assert_hard_rules(plan_input: PlanInput, result: PlanResult) -> None:
    """Every plan, overloaded or not, must respect the hard rules (objective O3)."""
    assert result.has_plan
    members = {m.id: m for m in plan_input.members}
    counts = Counter(a.occurrence for a in result.assignments)
    assert counts == Counter(range(len(plan_input.occurrences))), "each occurrence assigned exactly once"
    for a in result.assignments:
        occ = plan_input.occurrences[a.occurrence]
        assert a.day in occ.days, "only on an allowed day"
        assert occ.pinned_to in (None, a.member_id), "pinned occurrences go to their member"
        assert members[a.member_id].free_min[a.day] > 0, "nobody gets a task on a day they are unavailable"
    assert sum(result.minutes.values()) == sum(o.duration_min for o in plan_input.occurrences)


def make_solver(**kwargs) -> AllocationSolver:
    """Solver for tests: 2 CP-SAT workers instead of 8, to keep memory use low on small machines."""
    return AllocationSolver(**{"num_workers": 2, **kwargs})
