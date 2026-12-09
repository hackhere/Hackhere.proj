"""POST /chat (API contract section 6), POST /hotels/{id}/ask: questions about one
hotel from its page, and /me/chats: a signed-in person's saved chats."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status

from app.core.errors import ApiError
from app.core.rate_limit import RateLimiter, client_key
from app.core.security import CurrentUser, OptionalUser
from app.deps import Catalogue, Now, Store, Today, get_chat_limiter, get_chat_model
from app.features.ai_assistant import history
from app.features.ai_assistant.hotel_ask import HotelAskService
from app.features.ai_assistant.schemas import (
    ChatRequest,
    ChatResponse,
    SavedChat,
    SavedChatsResponse,
    SavedChatSummary,
    SavedMessage,
)
from app.features.ai_assistant.service import ChatService
from app.integrations.ai.provider import ChatModel
from app.schemas.common import ErrorResponse

logger = logging.getLogger(__name__)

router = APIRouter()
history_router = APIRouter(prefix="/me/chats")


@router.post("/chat", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    request: Request,
    catalogue: Catalogue,
    docs: Store,
    today: Today,
    now: Now,
    user: OptionalUser,
    model: Annotated[ChatModel | None, Depends(get_chat_model)],
    limiter: Annotated[RateLimiter, Depends(get_chat_limiter)],
) -> ChatResponse:
    """Reply to the last message of the conversation. Open to everyone, limited per
    caller to 10 messages a minute and 100 a day.

    Signed in, the chat is saved to the account (see `/me/chats`): send the returned
    `chatId` with the next message to continue it."""
    # Counted here, after the request is valid, so a malformed one doesn't use the limit.
    limiter.hit(client_key(request))
    reply = await ChatService(catalogue, docs, today, model).reply(body.messages)
    chat_id = None
    if user is not None:
        try:
            chat_id = await history.remember(
                docs, user["uid"], body.chat_id, body.messages, reply, now
            )
        except Exception:  # noqa: BLE001 - the reply matters more than saving it
            logger.exception("chat_not_saved")
    return ChatResponse(reply=reply, chat_id=chat_id)


@router.post(
    "/hotels/{hotel_id}/ask",
    response_model=ChatResponse,
    responses={404: {"model": ErrorResponse}, 429: {"model": ErrorResponse}},
    summary="Ask about one hotel",
)
async def ask_about_hotel(
    hotel_id: str,
    body: ChatRequest,
    request: Request,
    catalogue: Catalogue,
    docs: Store,
    today: Today,
    model: Annotated[ChatModel | None, Depends(get_chat_model)],
    limiter: Annotated[RateLimiter, Depends(get_chat_limiter)],
) -> ChatResponse:
    """Reply to the last message, about this hotel only, from its listing. The reply
    has no hotel cards. Open to everyone; counts towards the chat's limits."""
    service = HotelAskService(catalogue, docs, hotel_id, today, model)  # 404 first
    limiter.hit(client_key(request))
    return ChatResponse(reply=await service.reply(body.messages))


def _not_found() -> ApiError:
    return ApiError(404, "chat_not_found", "That chat isn't saved any more.")


@history_router.get("", response_model=SavedChatsResponse, summary="Saved chats")
async def list_saved_chats(user: CurrentUser, docs: Store) -> SavedChatsResponse:
    """The account's saved chats, newest first: at most 50."""
    records = await history.list_chats(docs, user["uid"])
    return SavedChatsResponse(
        chats=[
            SavedChatSummary(
                id=r.id, title=r.title, updated_at=r.updated_at, message_count=len(r.messages)
            )
            for r in records
        ]
    )


@history_router.get(
    "/{chat_id}",
    response_model=SavedChat,
    responses={404: {"model": ErrorResponse}},
    summary="One saved chat",
)
async def read_saved_chat(chat_id: str, user: CurrentUser, docs: Store) -> SavedChat:
    """Every message, oldest first, with the hotel cards each reply showed."""
    record = await history.get_chat(docs, user["uid"], chat_id)
    if record is None:
        raise _not_found()
    return SavedChat(
        id=record.id,
        title=record.title,
        created_at=record.created_at,
        updated_at=record.updated_at,
        messages=[
            SavedMessage.model_validate({"role": m.role, "text": m.text, "hotels": m.hotels})
            for m in record.messages
        ],
    )


@history_router.delete(
    "/{chat_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={404: {"model": ErrorResponse}},
    summary="Delete a saved chat",
)
async def delete_saved_chat(chat_id: str, user: CurrentUser, docs: Store) -> Response:
    if not await history.delete_chat(docs, user["uid"], chat_id):
        raise _not_found()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
