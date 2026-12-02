"""Input and output types of the solver (CA2 Figure 5).

Plain dataclasses: no FastAPI, Pydantic or SQLAlchemy, so the solver can be used and tested on its own.
Days are 0 = Monday ... 6 = Sunday. Member and task ids are whatever the caller uses (UUIDs, ints, strings).
"""
from __future__ import annotations

import enum
from collections.abc import Hashable, Mapping, Sequence
from dataclasses import dataclass, field

DAYS = 7
DAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MAX_FREE_MIN = 24 * 60


class SolveStatus(str, enum.Enum):
    OPTIMAL = "optimal"          # every objective level proven optimal
    FEASIBLE = "feasible"        # a plan, but some level stopped at its time budget: "may not be optimal"
    INFEASIBLE = "infeasible"    # no plan respects the hard rules; see PlanResult.problems
    NO_SOLUTION = "no_solution"  # time limit reached before any plan was found


@dataclass(frozen=True)
class MemberInput:
    id: Hashable
    share_pct: int                    # agreed share of the week's minutes, the shares add up to 100
    free_min: Sequence[int]           # 7 values; 0 = unavailable that day (hard rule), > 0 may be exceeded
    adjustment_min: int = 0           # carry-over from earlier weeks (drift compensation), moves the band
    dislike: Mapping[Hashable, float] = field(default_factory=dict)  # task_id -> normalised cost, missing = 0


@dataclass(frozen=True)
class Occurrence:
    task_id: Hashable
    duration_min: int
    days: Sequence[int]               # allowed days; the solver picks one of them
    pinned_to: Hashable | None = None  # member id, or None = the solver decides


@dataclass(frozen=True)
class PlanInput:
    members: Sequence[MemberInput]
    occurrences: Sequence[Occurrence]
    tolerance_pct: int = 5            # the split band is share ± tolerance

    def validate(self) -> None:
        """Raise ValueError for input the caller should never build (a bug, not a household problem)."""
        if not self.members:
            raise ValueError("a plan needs at least one member")
        ids = [m.id for m in self.members]
        if len(set(ids)) != len(ids):
            raise ValueError("member ids must be unique")
        if not 0 <= self.tolerance_pct <= 100:
            raise ValueError("tolerance_pct must be between 0 and 100")
        if sum(m.share_pct for m in self.members) != 100:
            raise ValueError("the members' shares must add up to 100")
        for m in self.members:
            if not 0 <= m.share_pct <= 100:
                raise ValueError(f"member {m.id!r}: share_pct must be between 0 and 100")
            if len(m.free_min) != DAYS or any(not 0 <= f <= MAX_FREE_MIN for f in m.free_min):
                raise ValueError(f"member {m.id!r}: free_min needs 7 values between 0 and {MAX_FREE_MIN}")
        for i, o in enumerate(self.occurrences):
            if o.duration_min <= 0:
                raise ValueError(f"occurrence {i}: duration_min must be positive")
            if not o.days or any(d not in range(DAYS) for d in o.days):
                raise ValueError(f"occurrence {i}: days must be a non-empty subset of 0..6")
            if o.pinned_to is not None and o.pinned_to not in ids:
                raise ValueError(f"occurrence {i}: pinned to unknown member {o.pinned_to!r}")


@dataclass(frozen=True)
class Problem:
    """Why no plan exists, in terms the household can act on (UC1 A2). `days` and `pinned_to` let the caller
    write the message with names ("Weekly shop (Sat, pinned to Sam): ..."); `reason` is a plain fallback."""
    task_id: Hashable | None          # None when the problem isn't tied to one task
    reason: str
    days: tuple[int, ...] = ()        # the occurrence's allowed days, none of them possible
    pinned_to: Hashable | None = None


@dataclass(frozen=True)
class Assignment:
    occurrence: int                   # index into PlanInput.occurrences
    member_id: Hashable
    day: int


@dataclass(frozen=True)
class PlanResult:
    status: SolveStatus
    assignments: tuple[Assignment, ...] = ()
    minutes: Mapping[Hashable, int] = field(default_factory=dict)        # minutes per member
    overload_min: Mapping[Hashable, Mapping[int, int]] = field(default_factory=dict)  # member -> day -> minutes over
    band_deviation_min: Mapping[Hashable, int] = field(default_factory=dict)  # < 0 under the band, > 0 over it
    problems: tuple[Problem, ...] = ()
    solve_ms: int = 0

    @property
    def has_plan(self) -> bool:
        return self.status in (SolveStatus.OPTIMAL, SolveStatus.FEASIBLE)

    @property
    def total_overload_min(self) -> int:
        return sum(sum(days.values()) for days in self.overload_min.values())

    @property
    def overloaded(self) -> bool:
        """The plan breaks a soft rule: someone is over their free time, or outside the split band (section 2.5.2)."""
        return self.total_overload_min > 0 or any(self.band_deviation_min.values())
