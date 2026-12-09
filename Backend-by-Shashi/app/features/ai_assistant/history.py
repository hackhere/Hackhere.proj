"""Saved chats in the document store: `users/{uid}/chats/{chatId}`.

A signed-in person's conversations with the trip planner are kept so they can be
opened again on any device, after logging out and back in. Guests' chats aren't
kept. Deleting the account deletes them.
"""

import secrets
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any

from app.core.documents import Documents, dump, load
from app.features.ai_assistant.schemas import ChatMessage, ChatReply, ChatRole

# The newest chats kept per person; older ones are deleted as new ones start.
MAX_CHATS = 50
# The newest messages kept per chat (the chat itself sends at most 50).
MAX_STORED_MESSAGES = 100
TITLE_LENGTH = 60


@dataclass(frozen=True)
class StoredMessage:
    role: str  # "user" or "assistant"
    text: str
    # Assistant messages: the hotel cards shown, as HotelSuggestion fields.
    hotels: list[dict[str, Any]] = field(default_factory=list)


@dataclass(frozen=True)
class ChatRecord:
    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    messages: list[StoredMessage]


def chats_path(uid: str) -> str:
    return f"users/{uid}/chats"


def chat_path(uid: str, chat_id: str) -> str:
    return f"{chats_path(uid)}/{chat_id}"


def new_chat_id() -> str:
    return "chat_" + secrets.token_hex(8)


def title_from(text: str) -> str:
    """The first question, on one line, shortened to fit a list."""
    line = " ".join(text.split())
    if len(line) <= TITLE_LENGTH:
        return line
    return line[: TITLE_LENGTH - 1].rstrip() + "…"


def _load(data: dict[str, Any]) -> ChatRecord:
    return load(ChatRecord, data)


async def get_chat(docs: Documents, uid: str, chat_id: str) -> ChatRecord | None:
    data = await docs.get(chat_path(uid, chat_id))
    return _load(data) if data else None


async def list_chats(docs: Documents, uid: str) -> list[ChatRecord]:
    """Newest first."""
    found = await docs.query(
        chats_path(uid), order_by="updated_at", descending=True, limit=MAX_CHATS
    )
    return [_load(doc.data) for doc in found]


async def save_chat(docs: Documents, uid: str, record: ChatRecord) -> None:
    trimmed = replace(record, messages=record.messages[-MAX_STORED_MESSAGES:])
    await docs.set(chat_path(uid, record.id), dump(trimmed))


async def prune_chats(docs: Documents, uid: str) -> None:
    """Deletes the oldest chats past the newest MAX_CHATS."""
    found = await docs.query(chats_path(uid), order_by="updated_at", descending=True)
    for doc in found[MAX_CHATS:]:
        await docs.delete(doc.path)


async def delete_chat(docs: Documents, uid: str, chat_id: str) -> bool:
    """False if there was no such chat."""
    if await docs.get(chat_path(uid, chat_id)) is None:
        return False
    await docs.delete(chat_path(uid, chat_id))
    return True


async def forget_user(docs: Documents, uid: str) -> None:
    await docs.delete_tree(chats_path(uid))


async def remember(
    docs: Documents,
    uid: str,
    chat_id: str | None,
    messages: list[ChatMessage],
    reply: ChatReply,
    now: datetime,
) -> str:
    """Saves the question and its reply, and returns the chat's ID.

    Continuing a saved chat adds the last question and the reply to it. Otherwise
    (no ID, or one deleted meanwhile, perhaps on another device) a new chat starts
    with the conversation as sent, less the app's opening greeting.
    """
    answer = StoredMessage(
        role=ChatRole.ASSISTANT.value,
        text=reply.text,
        hotels=[hotel.model_dump(mode="json", by_alias=True) for hotel in reply.hotels],
    )
    existing = await get_chat(docs, uid, chat_id) if chat_id else None
    if existing is not None:
        question = messages[-1]
        record = replace(
            existing,
            updated_at=now,
            messages=[
                *existing.messages,
                StoredMessage(role=question.role.value, text=question.text),
                answer,
            ],
        )
        await save_chat(docs, uid, record)
        return record.id

    sent = list(messages)
    while sent and sent[0].role is ChatRole.ASSISTANT:
        sent.pop(0)
    record = ChatRecord(
        id=new_chat_id(),
        title=title_from(sent[0].text),  # the request ends with a question
        created_at=now,
        updated_at=now,
        messages=[*(StoredMessage(role=m.role.value, text=m.text) for m in sent), answer],
    )
    await save_chat(docs, uid, record)
    await prune_chats(docs, uid)
    return record.id
