"""POST /chat, contract section 6: the offline planner, the Claude tool loop (with a fake
model, never the network), the checks on Claude's answer, and the rate limit."""

import asyncio
import json
from typing import Any

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response  # what TestClient returns

from app.core.documents import MemoryDocuments
from app.core.errors import ApiError
from app.core.rate_limit import Limit, RateLimiter
from app.deps import get_chat_limiter, get_chat_model
from app.features.ai_assistant.planner import format_rupees
from app.features.ai_assistant.schemas import ChatMessage
from app.features.ai_assistant.service import MAX_TOOL_ROUNDS, ChatService, plain_text
from app.features.hotel_details.service import CatalogueService
from app.integrations.ai.provider import (
    AiProviderError,
    ModelTurn,
    Said,
    Stop,
    ToolCall,
    ToolResult,
    ToolResults,
)
from app.main import app
from tests.conftest import BASE_URL, TODAY, make_catalogue


def user(text: str) -> dict[str, Any]:
    return {"role": "user", "text": text}


def chat(client: TestClient, *messages: dict[str, Any]) -> Response:
    return client.post("/api/v1/chat", json={"messages": list(messages)})


def card_ids(response: Response) -> list[str]:
    return [h["id"] for h in response.json()["reply"]["hotels"]]


# The offline planner


def test_beach_request_lists_beach_hotels(client: TestClient) -> None:
    response = chat(client, user("Find hotels near the beach"))
    assert response.status_code == 200
    reply = response.json()["reply"]
    assert reply["role"] == "assistant"
    assert card_ids(response) == ["htl_cliff", "htl_hut"]
    assert "beach access" in reply["text"]
    assert reply["hotels"][0] == {
        "id": "htl_cliff",
        "name": "Cliff Resort",
        "area": "Vagator",
        "city": "Goa",
        "rating": 4.8,
        "pricePerNight": 10000,
        "imageUrl": f"{BASE_URL}/media/demo/htl_cliff-1.png",
    }


def test_follow_up_keeps_the_place_and_must_haves(client: TestClient) -> None:
    response = chat(
        client,
        user("Find hotels near the beach"),
        {"role": "assistant", "text": "Two beach stays.", "hotelIds": ["htl_cliff", "htl_hut"]},
        user("Anything under ₹5,000?"),
    )
    assert card_ids(response) == ["htl_hut"]
    assert "₹4,000 a night" in response.json()["reply"]["text"]


def test_city_and_sort_words(client: TestClient) -> None:
    assert card_ids(chat(client, user("cheapest hotels in goa"))) == ["htl_hut", "htl_cliff"]
    assert card_ids(chat(client, user("hotels in Bengaluru with parking"))) == ["htl_brick"]


def test_rating_and_budget_words(client: TestClient) -> None:
    assert card_ids(chat(client, user("Goa, rated 4.9 or more"))) == ["htl_hut"]
    assert card_ids(chat(client, user("somewhere under 5k"))) == ["htl_brick", "htl_hut"]


def test_unlisted_hotels_are_never_suggested(client: TestClient) -> None:
    response = chat(client, user("hotels in Ooty"))
    assert "htl_hidden" not in card_ids(response)


def test_greeting_gets_help_without_cards(client: TestClient) -> None:
    response = chat(client, user("hello"))
    reply = response.json()["reply"]
    assert reply["hotels"] == []
    assert "Bangalore and Goa" in reply["text"]


def test_no_match_says_so(client: TestClient) -> None:
    response = chat(client, user("Goa with a gym"))
    reply = response.json()["reply"]
    assert reply["hotels"] == []
    assert reply["text"].startswith("I couldn't find hotels in Goa with a gym")


@pytest.mark.parametrize(
    ("amount", "text"), [(999, "₹999"), (4800, "₹4,800"), (123456, "₹1,23,456")]
)
def test_rupees_use_indian_grouping(amount: int, text: str) -> None:
    assert format_rupees(amount) == text


# Request checks


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"messages": []}, "messages"),
        ({"messages": [{"role": "user", "text": "x" * 2001}]}, "messages"),
        ({"messages": [{"role": "user", "text": ""}]}, "messages"),
        ({"messages": [{"role": "bot", "text": "hi"}]}, "messages"),
        ({"messages": [user("hi")] * 51}, "messages"),
    ],
)
def test_bad_requests(client: TestClient, body: dict[str, Any], field: str) -> None:
    response = client.post("/api/v1/chat", json=body)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_request"
    assert response.json()["error"]["field"] == field


def test_last_message_must_be_the_users(client: TestClient) -> None:
    response = chat(client, user("hi"), {"role": "assistant", "text": "Hello!"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_request"


# Rate limit


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_over_the_limit_is_429_with_retry_after(client: TestClient) -> None:
    clock = FakeClock()
    limiter = RateLimiter((Limit(2, 60),), "Slow down.", clock)
    app.dependency_overrides[get_chat_limiter] = lambda: limiter
    assert chat(client, user("hi")).status_code == 200
    clock.now += 10
    assert chat(client, user("hi")).status_code == 200
    clock.now += 5
    response = chat(client, user("hi"))
    assert response.status_code == 429
    assert response.json()["error"] == {
        "code": "too_many_attempts",
        "message": "Slow down.",
        "retryAfter": 45,
    }
    assert response.headers["Retry-After"] == "45"
    clock.now += 45
    assert chat(client, user("hi")).status_code == 200


def test_invalid_requests_do_not_use_the_limit(client: TestClient) -> None:
    limiter = RateLimiter((Limit(1, 60),), "Slow down.", FakeClock())
    app.dependency_overrides[get_chat_limiter] = lambda: limiter
    assert client.post("/api/v1/chat", json={"messages": []}).status_code == 400
    assert chat(client, user("hi")).status_code == 200


def test_daily_limit_and_separate_callers() -> None:
    clock = FakeClock()
    limiter = RateLimiter((Limit(10, 60), Limit(3, 86_400)), "Slow down.", clock)
    for _ in range(3):
        limiter.hit("a")
        clock.now += 120
    with pytest.raises(ApiError) as caught:
        limiter.hit("a")
    assert caught.value.retry_after == 86_400 - 360
    limiter.hit("b")  # another caller has their own count


# Claude, through a fake model


class FakeModel:
    """Plays back scripted turns and records each request."""

    def __init__(self, *turns: ModelTurn | Exception) -> None:
        self.turns = list(turns)
        self.requests: list[dict[str, Any]] = []

    async def complete(self, **request: Any) -> ModelTurn:
        # A copy, since the service keeps adding to the conversation.
        self.requests.append({**request, "conversation": list(request["conversation"])})
        turn = self.turns.pop(0)
        if isinstance(turn, Exception):
            raise turn
        return turn


def final(text: str, hotel_ids: list[str]) -> ModelTurn:
    return ModelTurn(Stop.DONE, json.dumps({"text": text, "hotelIds": hotel_ids}))


def tool_turn(*calls: tuple[str, dict[str, Any]]) -> ModelTurn:
    tool_calls = [ToolCall(f"tu_{i}", name, args) for i, (name, args) in enumerate(calls)]
    return ModelTurn(Stop.TOOL_USE, "", tool_calls, native="the provider's own reply")


def service(model: FakeModel | None, deadline: float = 5.0) -> ChatService:
    return ChatService(
        CatalogueService(make_catalogue(), BASE_URL), MemoryDocuments(), TODAY, model, deadline
    )


def messages(*texts: str) -> list[ChatMessage]:
    return [ChatMessage.model_validate(user(text)) for text in texts]


def tool_results(model: FakeModel, request: int) -> list[ToolResult]:
    conversation = model.requests[request]["conversation"]
    assert isinstance(conversation[-2], ModelTurn)  # the model's turn goes back first
    assert isinstance(conversation[-1], ToolResults)
    results: list[ToolResult] = conversation[-1].results
    return results


async def test_claude_searches_then_answers_with_checked_cards() -> None:
    model = FakeModel(
        tool_turn(("search_hotels", {"destination": "Goa", "amenities": ["beachAccess"]})),
        final(
            "**Cliff Resort** is on a cliff above the sea.",
            ["htl_cliff", "htl_made_up", "htl_cliff", "htl_hidden"],
        ),
    )
    reply = await service(model).reply(messages("Beach hotels in Goa?"))

    assert reply.text == "Cliff Resort is on a cliff above the sea."
    assert [h.id for h in reply.hotels] == ["htl_cliff"]  # invented and unlisted dropped

    first = model.requests[0]
    assert "Monday, 7 December 2026" in first["system"][1]
    cities = "Bangalore: 1 hotel, from ₹3,001 to ₹3,001 a night\nGoa: 2 hotels"
    assert cities in first["system"][1]
    assert [t.name for t in first["tools"]] == [
        "search_hotels",
        "get_hotel_details",
        "get_hotel_reviews",
        "list_offers",
        "price_stay",
    ]

    [result] = tool_results(model, 1)
    assert (result.call_id, result.name, result.is_error) == ("tu_0", "search_hotels", False)
    found = json.loads(result.content)
    assert found["matched"] == 2
    assert [h["id"] for h in found["hotels"]] == ["htl_cliff", "htl_hut"]
    assert found["prices"].startswith("usual")


async def test_search_tool_with_dates_checks_rooms() -> None:
    model = FakeModel(
        tool_turn(
            (
                "search_hotels",
                {"destination": "Goa", "checkIn": "2026-12-11", "checkOut": "2026-12-13"},
            )
        ),
        final("ok", []),
    )
    await service(model).reply(messages("Goa this weekend"))
    found = json.loads(tool_results(model, 1)[0].content)
    assert found["prices"] == "for this stay"
    assert {h["id"]: h["pricePerNight"] for h in found["hotels"]} == {
        "htl_cliff": 12000,
        "htl_hut": 4000,
    }


async def test_details_tool_leaves_out_pictures() -> None:
    model = FakeModel(tool_turn(("get_hotel_details", {"hotelId": "htl_cliff"})), final("ok", []))
    await service(model).reply(messages("Tell me about Cliff Resort"))
    details = json.loads(tool_results(model, 1)[0].content)
    assert details["checkInTime"] == "14:00"
    assert details["policies"] == ["Government photo ID required at check-in."]
    assert "photos" not in details and "imageUrl" not in details
    assert all("photos" not in room for room in details["rooms"])


@pytest.mark.parametrize(
    ("name", "args", "message"),
    [
        ("search_hotels", {"checkIn": "2026-12-11"}, "Give both checkIn and checkOut"),
        ("search_hotels", {"amenities": ["helipad"]}, "Invalid input. amenities.0"),
        ("search_hotels", {"checkIn": "2026-12-01", "checkOut": "2026-12-02"}, "in the past"),
        ("get_hotel_details", {"hotelId": "htl_nope"}, "This hotel isn't listed."),
        ("book_room", {}, "There is no tool called book_room."),
    ],
)
async def test_tool_mistakes_go_back_to_claude(
    name: str, args: dict[str, Any], message: str
) -> None:
    model = FakeModel(tool_turn((name, args)), final("Sorry about that.", []))
    reply = await service(model).reply(messages("hi"))
    assert reply.text == "Sorry about that."
    [result] = tool_results(model, 1)
    assert result.is_error is True
    assert message in result.content


async def test_several_tool_calls_in_one_turn() -> None:
    model = FakeModel(
        tool_turn(
            ("get_hotel_details", {"hotelId": "htl_cliff"}),
            ("get_hotel_details", {"hotelId": "htl_hut"}),
        ),
        final("Compared.", ["htl_hut", "htl_cliff"]),
    )
    reply = await service(model).reply(messages("Compare them"))
    assert [r.call_id for r in tool_results(model, 1)] == ["tu_0", "tu_1"]
    assert [h.id for h in reply.hotels] == ["htl_hut", "htl_cliff"]


async def test_refusal_gets_a_polite_reply() -> None:
    reply = await service(FakeModel(ModelTurn(Stop.REFUSED, ""))).reply(messages("..."))
    assert reply.text.startswith("Sorry, I can't help with that.")
    assert reply.hotels == []


@pytest.mark.parametrize(
    "turns",
    [
        [AiProviderError("down")],
        [ModelTurn(Stop.DONE, "not json")],
        [ModelTurn(Stop.DONE, json.dumps({"text": "  ", "hotelIds": []}))],
        [ModelTurn(Stop.CUT_OFF, "")],
        [tool_turn(("search_hotels", {}))] * (MAX_TOOL_ROUNDS + 1),
    ],
)
async def test_falls_back_to_the_planner(turns: list[ModelTurn | Exception]) -> None:
    reply = await service(FakeModel(*turns)).reply(messages("Find hotels near the beach"))
    assert [h.id for h in reply.hotels] == ["htl_cliff", "htl_hut"]


async def test_slow_model_falls_back_to_the_planner() -> None:
    class SlowModel(FakeModel):
        async def complete(self, **request: Any) -> ModelTurn:
            await asyncio.sleep(1)
            return final("too late", [])

    reply = await service(SlowModel(), deadline=0.05).reply(messages("hotels in goa"))
    assert reply.text != "too late"
    assert [h.id for h in reply.hotels] == ["htl_cliff", "htl_hut"]


async def test_conversation_sent_to_claude() -> None:
    model = FakeModel(final("ok", []))
    history = [
        ChatMessage.model_validate(m)
        for m in [
            {"role": "assistant", "text": "Hi! Where to?"},
            user("Goa"),
            user("near the beach"),
            {"role": "assistant", "text": "Two stays.", "hotelIds": ["htl_cliff", "htl_hut"]},
            user("cheaper?"),
        ]
    ]
    await service(model).reply(history)
    assert model.requests[0]["conversation"] == [
        Said("user", "Goa\n\nnear the beach"),
        Said("assistant", "Two stays.\n\n[Cards shown: htl_cliff, htl_hut]"),
        Said("user", "cheaper?"),
    ]


def test_endpoint_uses_the_model_when_set(client: TestClient) -> None:
    app.dependency_overrides[get_chat_model] = lambda: FakeModel(final("From Claude.", []))
    assert chat(client, user("hi")).json()["reply"] == {
        "role": "assistant",
        "text": "From Claude.",
        "hotels": [],
    }


async def test_json_in_a_code_fence_is_accepted() -> None:
    fenced = '```json\n{"text": "Try Cliff Resort.", "hotelIds": ["htl_cliff"]}\n```'
    reply = await service(FakeModel(ModelTurn(Stop.DONE, fenced))).reply(messages("hi"))
    assert reply.text == "Try Cliff Resort."
    assert [h.id for h in reply.hotels] == ["htl_cliff"]


def test_plain_text_strips_markdown() -> None:
    assert plain_text("## Pick\n**Cliff** has a `pool`\n- one\n* two") == (
        "Pick\nCliff has a pool\n• one\n• two"
    )
