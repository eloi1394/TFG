"""Task endpoints of a week (block 3: US8, US9). Any member reads them; only admins change them, in a draft week."""
from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.days import days_in_mask, task_minutes
from app.db import get_async_session
from app.deps import current_membership, require_admin
from app.models import Membership, Task
from app.schemas import TaskRead, TaskWrite
from app.services import tasks as service
from app.services.weeks import get_household_week

router = APIRouter(prefix="/weeks/{week_id}/tasks", tags=["tasks"])


def to_read(task: Task) -> TaskRead:
    return TaskRead(id=task.id, name=task.name, duration_min=task.duration_min, frequency=task.frequency,
                    days=days_in_mask(task.days_mask), pinned_user_id=task.pinned_user_id,
                    minutes_per_week=task_minutes(task), copied_from_id=task.copied_from_id)


@router.get("", response_model=list[TaskRead])
async def list_tasks(week_id: int, session: AsyncSession = Depends(get_async_session),
                     me: Membership = Depends(current_membership)):
    week = await get_household_week(session, me.household_id, week_id)
    return [to_read(t) for t in await service.list_tasks(session, week)]


@router.post("", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
async def create_task(week_id: int, body: TaskWrite, session: AsyncSession = Depends(get_async_session),
                      me: Membership = Depends(require_admin)):
    """409 WEEK_NOT_DRAFT / WEEK_CLOSED, or PINNED_MEMBER_NOT_IN_WEEK."""
    week = await get_household_week(session, me.household_id, week_id)
    return to_read(await service.create_task(session, week, **body.model_dump()))


@router.put("/{task_id}", response_model=TaskRead)
async def update_task(week_id: int, task_id: int, body: TaskWrite, session: AsyncSession = Depends(get_async_session),
                      me: Membership = Depends(require_admin)):
    week = await get_household_week(session, me.household_id, week_id)
    return to_read(await service.update_task(session, week, task_id, **body.model_dump()))


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(week_id: int, task_id: int, session: AsyncSession = Depends(get_async_session),
                      me: Membership = Depends(require_admin)):
    week = await get_household_week(session, me.household_id, week_id)
    await service.delete_task(session, week, task_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
