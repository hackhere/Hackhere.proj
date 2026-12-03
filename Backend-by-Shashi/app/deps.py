from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, HTTPException

from app.core.roles import Role
from app.core.security import AuthenticatedUser, get_current_user


def require_role(*allowed_roles: Role) -> Callable[..., Awaitable[AuthenticatedUser]]:
    async def check_role(
        user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    ) -> AuthenticatedUser:
        if not any(role in user["roles"] for role in allowed_roles):
            raise HTTPException(
                status_code=403,
                detail={
                    "code": "ROLE_REQUIRED",
                    "message": "Your account does not have a role allowed for this action.",
                    "details": {"allowed_roles": [role.value for role in allowed_roles]},
                },
            )
        return user

    return check_role
