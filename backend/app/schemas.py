"""Pydantic API schemas, kept separate from the database models (decision 2026-10-04)."""
import uuid
from datetime import date, datetime
from typing import Annotated

from fastapi_users import schemas
from pydantic import BaseModel, ConfigDict, Field

from app.models import Role, SolverStatus, WeekStatus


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
