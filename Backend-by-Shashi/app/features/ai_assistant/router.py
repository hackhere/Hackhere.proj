"""POST /chat (API contract section 6)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.core.rate_limit import RateLimiter, client_key
from app.deps import Catalogue, Today, get_chat_limiter, get_chat_model
from app.features.ai_assistant.schemas import ChatRequest, ChatResponse
from app.features.ai_assistant.service import ChatService
from app.integrations.ai.provider import ChatModel

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    request: Request,
    catalogue: Catalogue,
    today: Today,
    model: Annotated[ChatModel | None, Depends(get_chat_model)],
    limiter: Annotated[RateLimiter, Depends(get_chat_limiter)],
) -> ChatResponse:
    """Reply to the last message of the conversation. Open to everyone, limited per
    caller to 10 messages a minute and 100 a day."""
    # Counted here, after the request is valid, so a malformed one doesn't use the limit.
    limiter.hit(client_key(request))
    reply = await ChatService(catalogue, today, model).reply(body.messages)
    return ChatResponse(reply=reply)
