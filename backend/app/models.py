"""SQLAlchemy models: the tables of the report's section 2.3 (Figure 3).

A week is a self-contained snapshot: tasks, availability, shares and ratings are stored per week.
Results (completion, drift, overload) are calculated, not stored.
"""
import enum
import uuid
from datetime import date, datetime

from fastapi_users.db import SQLAlchemyBaseUserTableUUID
from fastapi_users_db_sqlalchemy.generics import GUID
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


def enum_column(enum_class: type[enum.Enum]) -> Enum:
    """Store enums as their text value, with a CHECK constraint (works on SQLite and PostgreSQL)."""
    return Enum(enum_class, native_enum=False, create_constraint=True, length=20,
                values_callable=lambda e: [m.value for m in e], name=enum_class.__name__.lower())


class Role(str, enum.Enum):
    admin = "admin"
    member = "member"


class DriftMode(str, enum.Enum):
    show = "show"
    carry_over = "carry_over"


class WeekStatus(str, enum.Enum):
    draft = "draft"
    confirmed = "confirmed"
    closed = "closed"


class SolverStatus(str, enum.Enum):
    optimal = "optimal"
    feasible = "feasible"


class Frequency(str, enum.Enum):
    once = "once"
    each_day = "each_day"


class StepGap(str, enum.Enum):
    same_day = "same_day"
    next_day = "next_day"


class CreatedAt:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class User(SQLAlchemyBaseUserTableUUID, CreatedAt, Base):
    # id, email, hashed_password, is_active, is_superuser, is_verified come from FastAPI-Users
    display_name: Mapped[str] = mapped_column(String(50))

    membership: Mapped["Membership | None"] = relationship(back_populates="user")


class Household(CreatedAt, Base):
    __tablename__ = "household"
    __table_args__ = (CheckConstraint("tolerance_pct BETWEEN 0 AND 50", name="ck_household_tolerance"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60))
    join_code: Mapped[str] = mapped_column(String(8), unique=True)
    tolerance_pct: Mapped[int] = mapped_column(SmallInteger, default=5)
    drift_mode: Mapped[DriftMode] = mapped_column(enum_column(DriftMode), default=DriftMode.show)  # Should

    memberships: Mapped[list["Membership"]] = relationship(back_populates="household", cascade="all, delete-orphan")


class Membership(CreatedAt, Base):
    __tablename__ = "membership"
    __table_args__ = (CheckConstraint("share_pct BETWEEN 0 AND 100", name="ck_membership_share"),
                      CheckConstraint("color_index BETWEEN 0 AND 5", name="ck_membership_color"))

    id: Mapped[int] = mapped_column(primary_key=True)
    household_id: Mapped[int] = mapped_column(ForeignKey("household.id", ondelete="CASCADE"))
    # unique = one household per account; dropping it would allow several
    user_id: Mapped[uuid.UUID] = mapped_column(GUID, ForeignKey("user.id"), unique=True)
    role: Mapped[Role] = mapped_column(enum_column(Role))
    share_pct: Mapped[int] = mapped_column(SmallInteger, default=0)
    # U8: the colour the member chose (an index into the app's 6 member colours); None = by order of joining
    color_index: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)

    household: Mapped[Household] = relationship(back_populates="memberships")
    user: Mapped[User] = relationship(back_populates="membership")


class Week(CreatedAt, Base):
    __tablename__ = "week"
    __table_args__ = (
        UniqueConstraint("household_id", "start_date", name="uq_week_household_start"),
        CheckConstraint("tolerance_pct BETWEEN 0 AND 50", name="ck_week_tolerance"),
        # at most one week being prepared per household; confirmed weeks can run alongside it (U2)
        Index("uq_week_one_draft", "household_id", unique=True,
              sqlite_where=text("status = 'draft'"), postgresql_where=text("status = 'draft'")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    household_id: Mapped[int] = mapped_column(ForeignKey("household.id", ondelete="CASCADE"))
    start_date: Mapped[date] = mapped_column(Date)
    status: Mapped[WeekStatus] = mapped_column(enum_column(WeekStatus), default=WeekStatus.draft)
    tolerance_pct: Mapped[int] = mapped_column(SmallInteger)
    plan_generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    solver_status: Mapped[SolverStatus | None] = mapped_column(enum_column(SolverStatus))
    solve_ms: Mapped[int | None] = mapped_column(Integer)
    # R1: goes up with every change that discards the plan and with every new plan, so a plan made from outdated
    # data (or one the admin hasn't seen) can't be saved or confirmed
    revision: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # polish A4: a week started while under way (audit B1) plans nothing on the days already past (0 = Monday)
    first_day: Mapped[int] = mapped_column(SmallInteger, default=0, server_default="0")
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class WeekMember(CreatedAt, Base):
    __tablename__ = "week_member"
    __table_args__ = (CheckConstraint("share_pct BETWEEN 0 AND 100", name="ck_week_member_share"),)

    week_id: Mapped[int] = mapped_column(ForeignKey("week.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID, ForeignKey("user.id"), primary_key=True)
    share_pct: Mapped[int] = mapped_column(SmallInteger)
    adjustment_min: Mapped[int] = mapped_column(Integer, default=0)  # Should


class Availability(CreatedAt, Base):
    __tablename__ = "availability"
    __table_args__ = (
        ForeignKeyConstraint(["week_id", "user_id"], ["week_member.week_id", "week_member.user_id"],
                             ondelete="CASCADE", name="fk_availability_week_member"),
        CheckConstraint("weekday BETWEEN 0 AND 6", name="ck_availability_weekday"),
        CheckConstraint("free_min BETWEEN 0 AND 1440", name="ck_availability_free_min"),
    )

    week_id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID, primary_key=True)
    weekday: Mapped[int] = mapped_column(SmallInteger, primary_key=True)  # 0 = Monday
    free_min: Mapped[int] = mapped_column(SmallInteger)  # 0 = unavailable (hard rule)


class Task(CreatedAt, Base):
    __tablename__ = "task"
    __table_args__ = (
        ForeignKeyConstraint(["week_id", "pinned_user_id"], ["week_member.week_id", "week_member.user_id"],
                             name="fk_task_pinned_week_member"),
        CheckConstraint("duration_min BETWEEN 1 AND 1440", name="ck_task_duration"),
        CheckConstraint("days_mask BETWEEN 1 AND 127", name="ck_task_days_mask"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    week_id: Mapped[int] = mapped_column(ForeignKey("week.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(60))
    duration_min: Mapped[int] = mapped_column(SmallInteger)
    frequency: Mapped[Frequency] = mapped_column(enum_column(Frequency))
    days_mask: Mapped[int] = mapped_column(SmallInteger)  # one bit per weekday, Monday = 1
    pinned_user_id: Mapped[uuid.UUID | None] = mapped_column(GUID)
    copied_from_id: Mapped[int | None] = mapped_column(ForeignKey("task.id", ondelete="SET NULL"))
    prev_step_id: Mapped[int | None] = mapped_column(ForeignKey("task.id", ondelete="SET NULL"))  # Should
    step_gap: Mapped[StepGap | None] = mapped_column(enum_column(StepGap))  # Should
    step_same_person: Mapped[bool] = mapped_column(Boolean, default=True)  # Should


class Assignment(CreatedAt, Base):
    __tablename__ = "assignment"
    __table_args__ = (
        UniqueConstraint("task_id", "weekday", name="uq_assignment_task_weekday"),
        CheckConstraint("weekday BETWEEN 0 AND 6", name="ck_assignment_weekday"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("task.id", ondelete="CASCADE"))
    user_id: Mapped[uuid.UUID] = mapped_column(GUID, ForeignKey("user.id"))
    weekday: Mapped[int] = mapped_column(SmallInteger)
    done: Mapped[bool] = mapped_column(Boolean, default=False)
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    manually_edited: Mapped[bool] = mapped_column(Boolean, default=False)  # Should
    locked: Mapped[bool] = mapped_column(Boolean, default=False)  # Could


class Rating(CreatedAt, Base):  # Should
    __tablename__ = "rating"
    __table_args__ = (CheckConstraint("score BETWEEN 1 AND 5", name="ck_rating_score"),)

    user_id: Mapped[uuid.UUID] = mapped_column(GUID, ForeignKey("user.id"), primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("task.id", ondelete="CASCADE"), primary_key=True)
    score: Mapped[int] = mapped_column(SmallInteger)
