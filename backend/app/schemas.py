"""Pydantic API schemas, kept separate from the database models (decision 2026-10-04)."""
import uuid

from fastapi_users import schemas
from pydantic import BaseModel, Field

from app.models import Role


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
