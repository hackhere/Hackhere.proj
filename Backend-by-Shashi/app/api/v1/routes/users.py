from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.security import AuthenticatedUser, get_current_user
from app.schemas.users import CurrentUserResponse

router = APIRouter()


@router.get("/me", response_model=CurrentUserResponse, summary="Get the signed-in user")
async def read_current_user(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> CurrentUserResponse:
    return CurrentUserResponse(**user)
