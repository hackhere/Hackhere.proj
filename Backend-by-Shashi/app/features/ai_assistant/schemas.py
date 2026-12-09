"""AI chat (API contract section 6; message limit from the v0.4 proposal, section 3.3;
saved chats from the v0.5 proposal, section 6.5)."""

from datetime import datetime
from enum import StrEnum
from typing import Literal, Self

from pydantic import Field, model_validator

from app.schemas.common import ApiModel, HotelSuggestion

MAX_MESSAGES = 50
MAX_USER_TEXT = 2000
MAX_SUGGESTIONS = 3


class ChatRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"


class ChatMessage(ApiModel):
    role: ChatRole
    text: str = Field(min_length=1)
    # Assistant messages only: the hotels that reply showed.
    hotel_ids: list[str] | None = None

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.role is ChatRole.USER:
            if len(self.text) > MAX_USER_TEXT:
                raise ValueError(f"A message can be at most {MAX_USER_TEXT} characters.")
            if self.hotel_ids:
                raise ValueError("Only assistant messages can have hotelIds.")
        return self


class ChatRequest(ApiModel):
    """The whole conversation, oldest first; the last message is the user's question."""

    messages: list[ChatMessage] = Field(min_length=1, max_length=MAX_MESSAGES)
    # Signed in: the saved chat this continues. Leave out to start a new one.
    chat_id: str | None = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def _ends_with_user(self) -> Self:
        if self.messages[-1].role is not ChatRole.USER:
            raise ValueError("The last message must be from the user.")
        return self


class ChatReply(ApiModel):
    role: Literal["assistant"] = "assistant"
    # Plain text, no Markdown; line breaks are kept.
    text: str
    hotels: list[HotelSuggestion] = Field(default_factory=list, max_length=MAX_SUGGESTIONS)


class ChatResponse(ApiModel):
    reply: ChatReply
    # Signed in: the saved chat, to send back with the next message. Null for guests.
    chat_id: str | None = None


class SavedChatSummary(ApiModel):
    id: str
    # The first question, shortened.
    title: str
    updated_at: datetime
    message_count: int


class SavedChatsResponse(ApiModel):
    """Newest first."""

    chats: list[SavedChatSummary]


class SavedMessage(ApiModel):
    role: ChatRole
    text: str
    hotels: list[HotelSuggestion] = Field(default_factory=list)


class SavedChat(ApiModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    messages: list[SavedMessage]
