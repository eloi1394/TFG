"""Solver basics: input validation, the feasibility pre-check, the hard rules and the time limit."""
import ast
import pathlib

import pytest

from app.solver import (FeasibilityCheck, MemberInput, Occurrence, PlanInput, Problem,
                        SolveStatus)
from solver_helpers import assert_hard_rules, make_solver

ALL = range(7)
FREE = [60] * 7


def household(*occurrences, a_free=FREE, b_free=FREE, shares=(50, 50)):
    return PlanInput(members=[MemberInput("A", shares[0], a_free), MemberInput("B", shares[1], b_free)],
                     occurrences=list(occurrences))


# --- input validation: bugs in the caller, not household problems ---

@pytest.mark.parametrize("plan_input, message", [
    (PlanInput(members=[], occurrences=[]), "at least one member"),
    (household(shares=(60, 30)), "add up to 100"),
    (PlanInput(members=[MemberInput("A", 100, [60] * 6)], occurrences=[]), "7 values"),
    (PlanInput(members=[MemberInput("A", 50, FREE), MemberInput("A", 50, FREE)], occurrences=[]), "unique"),
    (household(Occurrence("t", 0, ALL)), "duration_min"),
    (household(Occurrence("t", 10, [])), "days"),
    (household(Occurrence("t", 10, [7])), "days"),
    (household(Occurrence("t", 10, ALL, pinned_to="C")), "unknown member"),
])
def test_invalid_input_raises(plan_input, message):
    with pytest.raises(ValueError, match=message):
        make_solver().solve(plan_input)


# --- feasibility pre-check (section 2.5.2, "Infeasible") ---

def test_precheck_passes_when_someone_is_available():
    assert FeasibilityCheck.check(household(Occurrence("t", 30, [5]))) == []


def test_precheck_names_the_task_and_the_pin():
    plan_input = household(Occurrence("shop", 60, [5], pinned_to="B"), b_free=[30] * 5 + [0, 120])
    assert FeasibilityCheck.check(plan_input) == [
        Problem("shop", "pinned to member 'B', who is unavailable on Sat", days=(5,), pinned_to="B")]


def test_precheck_reports_a_day_with_nobody_available_once():
    away = [60, 60, 60, 60, 60, 0, 60]
    # an each_day task gives one occurrence per day; only Saturday's is impossible, reported once
    plan_input = household(*[Occurrence("cook", 30, [d]) for d in ALL], Occurrence("cook", 30, [5]),
                           a_free=away, b_free=away)
    assert FeasibilityCheck.check(plan_input) == [Problem("cook", "no member is available on Sat", days=(5,))]


def test_infeasible_week_returns_problems_and_no_plan():
    result = make_solver().solve(household(Occurrence("shop", 60, [5], pinned_to="B"),
                                                b_free=[30] * 5 + [0, 120]))
    assert result.status == SolveStatus.INFEASIBLE
    assert not result.has_plan and result.assignments == ()
    assert [p.task_id for p in result.problems] == ["shop"]


# --- hard rules hold in every plan ---

def test_hard_rules_with_pins_and_unavailable_days():
    plan_input = household(
        Occurrence("cook", 30, [0]), Occurrence("cook", 30, [1]), Occurrence("cook", 30, [2]),
        Occurrence("shop", 60, [5, 6], pinned_to="A"),
        Occurrence("laundry", 45, ALL),
        Occurrence("bins", 10, [2], pinned_to="B"),
        a_free=[0, 0, 60, 60, 60, 0, 120], b_free=[30, 30, 30, 30, 30, 30, 0])
    result = make_solver().solve(plan_input)
    assert_hard_rules(plan_input, result)
    shop = next(a for a in result.assignments if plan_input.occurrences[a.occurrence].task_id == "shop")
    assert (shop.member_id, shop.day) == ("A", 6)  # A is pinned and only free on Sunday


def test_empty_week_is_a_valid_plan():
    result = make_solver().solve(household())
    assert result.status == SolveStatus.OPTIMAL
    assert result.assignments == () and not result.overloaded


# --- time limit (section 2.5.2, "Time limit") ---

def test_time_limit_with_no_plan_found_returns_no_solution():
    plan_input = household(*[Occurrence(f"t{i}", 15, ALL) for i in range(10)])
    result = make_solver(budgets_s=(0.0, 0.0, 0.0)).solve(plan_input)
    assert result.status == SolveStatus.NO_SOLUTION
    assert not result.has_plan and result.assignments == ()


def test_time_limit_in_a_later_level_keeps_the_plan_and_marks_it_feasible():
    plan_input = household(*[Occurrence(f"t{i}", 15, ALL) for i in range(10)])
    result = make_solver(budgets_s=(4.0, 0.0, 0.0)).solve(plan_input)
    assert result.status == SolveStatus.FEASIBLE  # "may not be optimal"
    assert_hard_rules(plan_input, result)


# --- architecture: the solver stays standalone (CA2 section 2.4.3) ---

def test_solver_package_has_no_web_or_database_imports():
    forbidden = {"fastapi", "fastapi_users", "pydantic", "sqlalchemy", "starlette"}
    package = pathlib.Path(__file__).parents[1] / "app" / "solver"
    for path in package.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [n.name for n in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names = [node.module or ""]
            else:
                continue
            for name in names:
                assert name.split(".")[0] not in forbidden, f"{path.name} imports {name}"


def test_large_carry_over_still_gives_a_plan():
    # a carry-over bigger than the whole week must make the plan unfair, never impossible
    plan_input = PlanInput(members=[MemberInput("A", 50, FREE, adjustment_min=-10_000),
                                    MemberInput("B", 50, FREE, adjustment_min=10_000)],
                           occurrences=[Occurrence(f"t{i}", 30, ALL) for i in range(4)])
    result = make_solver().solve(plan_input)
    assert_hard_rules(plan_input, result)
    assert result.minutes == {"A": 0, "B": 120}  # as close to the (clamped) band as possible
