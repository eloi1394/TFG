"""Pydantic API schemas, kept separate from the database models (decision 2026-10-04)."""
import uuid
from datetime import date, datetime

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
