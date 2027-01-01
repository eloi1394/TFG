"""Pydantic API schemas, kept separate from the database models (decision 2026-10-04)."""
import uuid
from datetime import date, datetime
from typing import Annotated

from fastapi_users import schemas
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator

from app.models import Frequency, Role, SolverStatus, WeekStatus


def _strip_not_blank(value: str) -> str:
    if not value.strip():
        raise ValueError("can't be blank")
    return value.strip()


Name = Annotated[str, Field(min_length=1, max_length=60), AfterValidator(_strip_not_blank)]
"""A household or task name: 1-60 characters, stored without surrounding spaces, never only spaces."""


class UserRead(schemas.BaseUser[uuid.UUID]):
    display_name: str


DisplayName = Annotated[str, Field(min_length=1, max_length=50), AfterValidator(_strip_not_blank)]
"""A person's name: 1-50 characters, without surrounding spaces, never only spaces (audit B10)."""


class UserCreate(schemas.BaseUserCreate):
    display_name: DisplayName


class UserUpdate(schemas.BaseUserUpdate):
    display_name: DisplayName | None = None


class HouseholdCreate(BaseModel):
    name: Name


class HouseholdJoin(BaseModel):
    code: str = Field(min_length=1, max_length=20)


class RoleUpdate(BaseModel):
    role: Role


class ShareIn(BaseModel):
    user_id: uuid.UUID
    share_pct: int = Field(ge=0, le=100)


class SplitUpdate(BaseModel):
    tolerance_pct: int = Field(ge=0, le=50)
    shares: list[ShareIn] = Field(min_length=1)


MEMBER_COLOR_COUNT = 6  # frontend theme.js MEMBER_COLORS


class MemberRead(BaseModel):
    user_id: uuid.UUID
    display_name: str
    role: Role
    share_pct: int
    color_index: int                 # the chosen colour, or by order of joining (U8)


class HouseholdRename(BaseModel):
    name: Name


class ColorUpdate(BaseModel):
    color_index: int = Field(ge=0, lt=MEMBER_COLOR_COUNT)


class HouseholdDelete(BaseModel):
    confirm_name: str = Field(max_length=60)  # the household's name, typed to confirm (U8)


class MemberAvailability(BaseModel):
    """One member's saved free time of a week (U5). free_min is None until they save it for this week: a
    suggestion copied from their last week isn't shown to the others."""
    user_id: uuid.UUID
    display_name: str
    free_min: list[int] | None


class HouseholdRead(BaseModel):
    id: int
    name: str
    tolerance_pct: int
    my_role: Role
    join_code: str | None  # only sent to admins
    members: list[MemberRead]


class WeekRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    start_date: date
    status: WeekStatus
    tolerance_pct: int
    first_day: int = 0           # polish A4: nothing is planned before this weekday (a week started mid-week)
    plan_generated_at: datetime | None
    solver_status: SolverStatus | None
    confirmed_at: datetime | None
    closed_at: datetime | None


class AvailabilityRead(BaseModel):
    free_min: list[int]          # 7 values, Monday first; 0 = unavailable
    saved: bool                  # saved for this week (counts as set, decision 3)
    prefilled_from: date | None  # start date of the earlier week the values come from, if not saved yet


class AvailabilityUpdate(BaseModel):
    free_min: list[Annotated[int, Field(ge=0, le=1440)]] = Field(min_length=7, max_length=7)


class WeekMemberSetup(BaseModel):
    user_id: uuid.UUID
    display_name: str
    share_pct: int
    availability_set: bool
    free_min: int                # total free minutes in the week (0 if not set)


class WeekSetupRead(BaseModel):
    week: WeekRead
    tolerance_pct: int
    members: list[WeekMemberSetup]
    missing_availability: list[str]  # names of members who haven't saved their free time
    task_count: int
    task_min: int                    # minutes of all task occurrences of the week
    free_min: int                    # free minutes of all members
    likely_overloaded: bool          # more task minutes than free minutes: a warning, not a block
    ready_to_generate: bool


class WeekConfirm(BaseModel):
    accept_overload: bool = False  # "Confirm anyway" for an overloaded plan (decision 4)
    # R1: the revision of the plan the admin is looking at (PlanRead.revision); 409 PLAN_CHANGED if it's outdated.
    # The app always sends it; without it, whatever plan is saved is confirmed.
    revision: int | None = None


class WeekStart(BaseModel):
    copy_last_week_tasks: bool = False  # US10: repeat last week's tasks (as they are, or to edit)
    # audit B1: start the week that's already under way (its Monday is in the past), e.g. a household that sets up
    # on a Wednesday. Only if no week of the household covers it.
    this_week: bool = False


class TaskWrite(BaseModel):
    """Create or replace a task. `days`: allowed weekdays, 0 = Monday. `once` = one occurrence on one of
    them (the planner picks), `each_day` = one occurrence on every one of them."""
    name: Name
    duration_min: int = Field(ge=1, le=1440)
    frequency: Frequency
    days: list[Annotated[int, Field(ge=0, le=6)]] = Field(min_length=1, max_length=7)
    pinned_user_id: uuid.UUID | None = None

    @field_validator("days")
    @classmethod
    def days_unique(cls, value: list[int]) -> list[int]:
        if len(set(value)) != len(value):
            raise ValueError("each day only once")
        return sorted(value)


class TaskTemplate(TaskWrite):
    """A recommended task (U4): added to a week as it is, then edited like any other. Never pinned."""
    key: str
    starter: bool                    # part of "Start with a typical home"


class TaskRead(BaseModel):
    id: int
    name: str
    duration_min: int
    frequency: Frequency
    days: list[int]
    pinned_user_id: uuid.UUID | None
    minutes_per_week: int            # once = duration; each_day = duration x number of days
    copied_from_id: int | None


class PlanMember(BaseModel):
    user_id: uuid.UUID
    display_name: str
    share_pct: int
    band_min: int                    # minutes the member should get: (share ± tolerance) of the week
    band_max: int
    minutes: int                     # minutes planned for them
    pct: float                       # their % of the week's task minutes
    free_min: list[int]              # their free minutes per day (7)
    overload_min: int                # minutes over their free time, in total
    overload_by_day: dict[int, int]  # weekday -> minutes over that day
    band_deviation_min: int          # < 0 under the band, > 0 over it, 0 inside


class PlanAssignment(BaseModel):
    id: int | None                   # the saved assignment (to tick it); None only in an unsaved result
    task_id: int
    task_name: str
    duration_min: int
    user_id: uuid.UUID
    display_name: str
    weekday: int                     # 0 = Monday
    done: bool
    done_at: datetime | None


class PlanProblem(BaseModel):
    task_id: int | None
    task_name: str | None
    days: list[int]
    pinned_user_id: uuid.UUID | None
    message: str                     # with names: "Weekly shop (Sat, pinned to Sam): Sam is unavailable on Saturday"


class PlanRead(BaseModel):
    """UC1 / screens S6-S8. status: optimal | feasible ("may not be optimal") | infeasible | no_solution (time
    limit) | null (no plan generated yet, or the last one was discarded by an edit)."""
    week_id: int
    revision: int  # R1: send it back when confirming
    status: str | None
    generated_at: datetime | None
    solve_ms: int | None
    overloaded: bool
    total_min: int
    tolerance_pct: int
    members: list[PlanMember]
    assignments: list[PlanAssignment]
    problems: list[PlanProblem]


class TickUpdate(BaseModel):
    done: bool


class TickRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    done: bool
    done_at: datetime | None


class ResultMember(BaseModel):
    user_id: uuid.UUID
    display_name: str
    share_pct: int
    tasks_planned: int
    tasks_done: int
    completion_pct: float | None     # tasks done / tasks planned; None if they had no tasks
    planned_min: int
    done_min: int
    done_pct: float | None           # their % of all the minutes done; None if nothing was done
    drift_pct: float | None          # done_pct - share_pct (percentage points)
    within_tolerance: bool           # |drift| <= the week's tolerance


class MissedTask(BaseModel):
    assignment_id: int
    task_name: str
    duration_min: int
    weekday: int
    user_id: uuid.UUID
    display_name: str


class WeekResults(BaseModel):
    """US25 / S13, calculated (CA2 section 2.3.5). For a confirmed week: the results so far, "missed" = not done yet."""
    week_id: int
    status: WeekStatus
    tolerance_pct: int
    overloaded: bool
    tasks_planned: int
    tasks_done: int
    completion_pct: float | None
    planned_min: int
    done_min: int
    members: list[ResultMember]
    missed: list[MissedTask]


class HistoryMember(BaseModel):
    user_id: uuid.UUID
    display_name: str
    completion_pct: float | None     # as in ResultMember
    drift_pct: float | None
    within_tolerance: bool


class HistoryWeek(BaseModel):
    """One closed week in the history list (US26, U7): the summary of its WeekResults."""
    week_id: int
    start_date: date
    overloaded: bool
    tasks_planned: int
    tasks_done: int
    completion_pct: float | None
    split_held: bool | None          # every member within the tolerance; None if nothing was done
    members: list[HistoryMember]


class Streaks(BaseModel):
    """Light progress, no points (U7): counted back from the most recent closed week."""
    weeks_in_a_row: int              # closed weeks one after another, with no week missing between them
    weeks_mostly_done: int           # of those, the latest ones in a row with >= MOSTLY_DONE_PCT of the tasks done
    mostly_done_pct: int


class WeekHistory(BaseModel):
    weeks: list[HistoryWeek]         # newest first
    streaks: Streaks
