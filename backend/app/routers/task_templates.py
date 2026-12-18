"""Recommended tasks (UI block U4): the catalogue the Tasks page offers. Any household member reads it."""
from fastapi import APIRouter, Depends

from app.deps import current_membership
from app.models import Membership
from app.schemas import TaskTemplate
from app.services.task_templates import templates

router = APIRouter(prefix="/task-templates", tags=["tasks"])


@router.get("", response_model=list[TaskTemplate])
async def list_templates(_me: Membership = Depends(current_membership)):
    return list(templates())
