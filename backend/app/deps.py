"""Permission dependencies shared by the routers (NF1: each household's data is visible only to its members).

    @router.get("/something")
    async def endpoint(me: Membership = Depends(current_membership)): ...   # any member
    async def endpoint(me: Membership = Depends(require_admin)): ...        # admins only
"""
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_async_session
from app.errors import Forbidden
from app.models import Membership, Role, User
from app.services.households import get_my_membership
from app.users import current_active_user


async def current_membership(session: AsyncSession = Depends(get_async_session),
                             user: User = Depends(current_active_user)) -> Membership:
    """The logged-in user's membership, with the household loaded. 401 if not logged in (FastAPI-Users),
    403 NOT_IN_HOUSEHOLD if they haven't created or joined one."""
    membership = await get_my_membership(session, user.id)
    if membership is None:
        raise Forbidden("NOT_IN_HOUSEHOLD")
    return membership


async def require_admin(membership: Membership = Depends(current_membership)) -> Membership:
    """Like current_membership, but 403 ADMIN_ONLY for members who aren't admins."""
    if membership.role != Role.admin:
        raise Forbidden("ADMIN_ONLY")
    return membership
