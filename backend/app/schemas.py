"""Pydantic API schemas, kept separate from the database models (decision 2026-10-04)."""
import uuid
from datetime import date, datetime
from typing import Annotated

from fastapi_users import schemas
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import Frequency, Role, SolverStatus, WeekStatus


class UserRead(schemas.BaseUser[uuid.UUID]):
    display_name: str


class UserCreate(schemas.BaseUserCreate):
    display_name: str = Field(min_length=1, max_length=50)


class UserUpdate(schemas.BaseUserUpdate):
    display_name: str | None = Field(default=None, min_length=1, max_length=50)


class HouseholdCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)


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


class MemberRead(BaseModel):
    user_id: uuid.UUID
    display_name: str
    role: Role
    share_pct: int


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



class WeekStart(BaseModel):
    copy_last_week_tasks: bool = False  # US10: repeat last week's tasks (as they are, or to edit)


class TaskWrite(BaseModel):
    """Create or replace a task. `days`: allowed weekdays, 0 = Monday. `once` = one occurrence on one of
    them (the planner picks), `each_day` = one occurrence on every one of them."""
    name: str = Field(min_length=1, max_length=60)
    duration_min: int = Field(ge=1, le=1440)
    frequency: Frequency
    days: list[Annotated[int, Field(ge=0, le=6)]] = Field(min_length=1, max_length=7)
    pinned_user_id: uuid.UUID | None = None

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("name can't be blank")
        return value.strip()

    @field_validator("days")
    @classmethod
    def days_unique(cls, value: list[int]) -> list[int]:
        if len(set(value)) != len(value):
            raise ValueError("each day only once")
        return sorted(value)


class TaskRead(BaseModel):
    id: int
    name: str
    duration_min: int
    frequency: Frequency
    days: list[int]
    pinned_user_id: uuid.UUID | None
    minutes_per_week: int            # once = duration; each_day = duration x number of days
    copied_from_id: int | None
