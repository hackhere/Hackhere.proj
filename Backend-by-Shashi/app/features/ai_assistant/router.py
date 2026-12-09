"""POST /chat (API contract section 6), and POST /hotels/{id}/ask: questions about one
hotel from its page."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.core.rate_limit import RateLimiter, client_key
from app.deps import Catalogue, Store, Today, get_chat_limiter, get_chat_model
from app.features.ai_assistant.hotel_ask import HotelAskService
from app.features.ai_assistant.schemas import ChatRequest, ChatResponse
from app.features.ai_assistant.service import ChatService
from app.integrations.ai.provider import ChatModel
from app.schemas.common import ErrorResponse

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    request: Request,
    catalogue: Catalogue,
    docs: Store,
    today: Today,
    model: Annotated[ChatModel | None, Depends(get_chat_model)],
    limiter: Annotated[RateLimiter, Depends(get_chat_limiter)],
) -> ChatResponse:
    """Reply to the last message of the conversation. Open to everyone, limited per
    caller to 10 messages a minute and 100 a day."""
    # Counted here, after the request is valid, so a malformed one doesn't use the limit.
    limiter.hit(client_key(request))
    reply = await ChatService(catalogue, docs, today, model).reply(body.messages)
    return ChatResponse(reply=reply)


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
