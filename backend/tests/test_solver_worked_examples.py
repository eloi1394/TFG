"""The fairness rules of CA2 section 2.5, as tests.

Part 1: the three worked examples of section 2.5.2 (feasible / overloaded / infeasible), same data as
project/spikes/worked_examples.py.
Part 2: how the planner shares the workload when the household can't meet its agreed split (objective O4),
and the order of the goals: free time first, then the split, then preferences.
"""
import pytest

from app.solver import MemberInput, Occurrence, PlanInput, Problem, SolveStatus
from solver_helpers import assert_hard_rules, make_solver

DAYS = range(7)
MON, TUE, WED, SAT, SUN = 0, 1, 2, 5, 6

# Household of section 2.5.2: A agreed 60 %, B 40 %, tolerance ± 5 %
A_FREE = [60, 60, 60, 60, 60, 120, 120]
B_FREE = [30, 30, 30, 30, 30, 0, 120]       # B unavailable on Saturday
A_AWAY = [0, 0, 0, 60, 60, 120, 120]        # A away Monday to Wednesday


def week_tasks(shop_days=(SAT, SUN), shop_pin=None):
    """Cooking 30 min and dishes 15 min every day, laundry 45 min once, weekly shop 60 min once: 420 min."""
    return ([Occurrence("cooking", 30, [d]) for d in DAYS]
            + [Occurrence("dishes", 15, [d]) for d in DAYS]
            + [Occurrence("laundry", 45, list(DAYS)),
               Occurrence("shop", 60, list(shop_days), pinned_to=shop_pin)])


def household(a_free, b_free, occurrences, shares=(60, 40)):
    return PlanInput(members=[MemberInput("A", shares[0], a_free), MemberInput("B", shares[1], b_free)],
                     occurrences=occurrences, tolerance_pct=5)


def pct(result, member):
    return 100 * result.minutes[member] / sum(result.minutes.values())


# --- Part 1: worked examples (section 2.5.2) ---

def test_example_1_feasible_week():
    plan_input = household(A_FREE, B_FREE, week_tasks())
    result = make_solver().solve(plan_input)

    assert result.status == SolveStatus.OPTIMAL
    assert_hard_rules(plan_input, result)
    assert result.total_overload_min == 0
    assert result.band_deviation_min == {"A": 0, "B": 0}
    assert 55 <= pct(result, "A") <= 65 and 35 <= pct(result, "B") <= 45
    assert not result.overloaded


def test_example_2_overloaded_week_when_a_is_away():
    plan_input = household(A_AWAY, B_FREE, week_tasks())
    result = make_solver().solve(plan_input)

    assert result.status == SolveStatus.OPTIMAL
    assert_hard_rules(plan_input, result)
    # Mon-Wed only B is available: cooking + dishes need 45 min a day and B has 30
    assert result.overload_min == {"A": {}, "B": {MON: 15, TUE: 15, WED: 15}}
    assert result.total_overload_min == 45
    assert result.overloaded
    # the overload can't be shared (A can't take any of it), but the split still stays within the band
    assert result.band_deviation_min == {"A": 0, "B": 0}


def test_example_3_infeasible_week_names_the_task():
    plan_input = household(A_FREE, B_FREE, week_tasks(shop_days=(SAT,), shop_pin="B"))
    result = make_solver().solve(plan_input)

    assert result.status == SolveStatus.INFEASIBLE
    assert not result.has_plan
    assert result.problems == (Problem("shop", "pinned to member 'B', who is unavailable on Sat", days=(SAT,), pinned_to="B"),)


@pytest.mark.parametrize("fix", ["allow Sunday", "remove the pin", "B free on Saturday"])
def test_example_3_each_suggested_fix_gives_a_plan(fix):
    # the message tells the admin what to change; each of the three changes of section 2.5.2 must work
    shop_days, pin, b_free = (SAT,), "B", B_FREE
    if fix == "allow Sunday":
        shop_days = (SAT, SUN)
    elif fix == "remove the pin":
        pin = None
    else:
        b_free = B_FREE[:SAT] + [60] + B_FREE[SAT + 1:]
    plan_input = household(A_FREE, b_free, week_tasks(shop_days=shop_days, shop_pin=pin))
    result = make_solver().solve(plan_input)
    assert_hard_rules(plan_input, result)


# --- Part 2: when the household can't meet its agreed split ---

def test_overload_is_shared_by_the_agreed_split():
    """O4: when everyone is available, each member's share of the overload is within ± 5 points of the split."""
    # Monday: 90 min of tasks (nine 10-min tasks) and only 20 free minutes each: 50 min of overload.
    # Tue-Sun: flexible tasks and plenty of free time, so the split band can be met whoever takes
    # Monday's overload. Only the O4 rule decides who does: A should take 60 % of it (30 min).
    tasks = ([Occurrence(f"mon{i}", 10, [MON]) for i in range(9)]
             + [Occurrence(f"flex{i}", 10, list(DAYS)[1:]) for i in range(30)])
    plan_input = household([20] + [120] * 6, [20] + [120] * 6, tasks)
    result = make_solver().solve(plan_input)

    assert_hard_rules(plan_input, result)
    assert result.total_overload_min == 50  # the least possible
    share_a = 100 * sum(result.overload_min["A"].values()) / result.total_overload_min
    assert 55 <= share_a <= 65, f"A got {share_a:.0f} % of the overload, agreed 60 %"
    assert result.band_deviation_min == {"A": 0, "B": 0}


def test_pins_beyond_the_split_go_to_the_pinned_member_and_the_rest_balances():
    """The split can't be met when B's pinned tasks alone exceed B's band: B keeps the pins (hard rule),
    every unpinned task goes to A, and the plan is marked overloaded because the split was missed."""
    tasks = ([Occurrence(f"pinned{i}", 60, list(DAYS), pinned_to="B") for i in range(4)]
             + [Occurrence(f"free{i}", 30, list(DAYS)) for i in range(2)])  # 300 min in total
    plan_input = household([120] * 7, [120] * 7, tasks)
    result = make_solver().solve(plan_input)

    assert result.status == SolveStatus.OPTIMAL
    assert_hard_rules(plan_input, result)
    assert result.minutes == {"A": 60, "B": 240}
    # B's band is 35-45 % of 300 = 105-135 min, A's is 55-65 % = 165-195 min
    assert result.band_deviation_min == {"A": 60 - 165, "B": 240 - 135}
    assert result.total_overload_min == 0
    assert result.overloaded  # missing the split counts as overloaded (section 2.5.2)


def test_free_time_comes_before_the_split():
    """Goal order (section 2.5.1): the planner misses the split rather than push someone over their free time."""
    a_free = [30, 0, 0, 0, 0, 0, 0]          # A can do 30 min this week without overload
    tasks = [Occurrence(f"t{i}", 30, list(DAYS)) for i in range(4)]  # 120 min; a 50/50 split wants 54-66 each
    plan_input = household(a_free, [120] * 7, tasks, shares=(50, 50))
    result = make_solver().solve(plan_input)

    assert_hard_rules(plan_input, result)
    assert result.total_overload_min == 0
    assert result.minutes == {"A": 30, "B": 90}
    assert result.band_deviation_min == {"A": 30 - 54, "B": 90 - 66}


def test_preferences_only_decide_within_the_split():
    """Goal order: preferences come last. A dislikes both tasks, but still gets the one the split requires,
    and gets the one A dislikes less."""
    members = [MemberInput("A", 50, [60] * 7, dislike={"bins": 2.0, "cook": 0.5}),
               MemberInput("B", 50, [60] * 7)]
    tasks = [Occurrence("bins", 30, list(DAYS)), Occurrence("cook", 30, list(DAYS))]
    plan_input = PlanInput(members=members, occurrences=tasks, tolerance_pct=0)
    result = make_solver().solve(plan_input)

    assert_hard_rules(plan_input, result)
    assert result.minutes == {"A": 30, "B": 30}
    a_tasks = {tasks[a.occurrence].task_id for a in result.assignments if a.member_id == "A"}
    assert a_tasks == {"cook"}
