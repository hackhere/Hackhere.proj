"""Questions about one hotel from its page (POST /hotels/{id}/ask).

The test hotel is Cliff Resort (conftest): Goa, pool, beach access and Wi-Fi, check-in
14:00, a Sea Double at ₹10,000 and a non-refundable Villa at ₹15,000.
"""

import json
from typing import Any

from fastapi.testclient import TestClient

from app.core.documents import MemoryDocuments
from app.deps import get_chat_model
from app.features.ai_assistant.hotel_ask import HotelAskService
from app.features.ai_assistant.schemas import ChatMessage
from app.features.hotel_details.service import CatalogueService
from app.integrations.ai.provider import AiProviderError, ModelTurn, Stop, ToolResults
from app.main import app
from tests.conftest import BASE_URL, TODAY, make_catalogue
from tests.test_chat import FakeModel, tool_turn

ASK = "/api/v1/hotels/htl_cliff/ask"


def ask(client: TestClient, *texts: str, path: str = ASK) -> Any:
    body = {"messages": [{"role": "user", "text": text} for text in texts]}
    return client.post(path, json=body)


def answer(client: TestClient, text: str) -> str:
    response = ask(client, text)
    assert response.status_code == 200, response.text
    reply = response.json()["reply"]
    assert reply["role"] == "assistant" and reply["hotels"] == []
    return str(reply["text"])


def test_the_app_can_tell_the_endpoint_exists(client: TestClient) -> None:
    # The app checks with a GET: 405 means "exists, POST only".
    assert client.get(ASK).status_code == 405
    assert ask(client, "hi", path="/api/v1/hotels/htl_nope/ask").status_code == 404


def test_offline_answers_come_from_the_listing(client: TestClient) -> None:
    assert "Check-in is from 14:00" in answer(client, "What time is check-in?")
    pool = answer(client, "Is there a pool and a gym?")
    assert "Yes, Cliff Resort has a pool." in pool
    assert "doesn't include a gym" in pool
    prices = answer(client, "How much does it cost?")
    assert "Sea Double ₹10,000" in prices and "Villa ₹15,000" in prices
    cancel = answer(client, "Can I cancel?")
    assert "Sea Double: Free cancellation until 48 hours" in cancel
    assert "Villa: This rate can't be refunded." in cancel
    assert "Government photo ID" in answer(client, "Are there any rules?")
    general = answer(client, "Tell me about it")
    assert general.startswith("Cliff Resort is in Vagator, Goa")


def test_the_model_answers_with_the_hotel_facts_and_prices(client: TestClient) -> None:
    model = FakeModel(
        tool_turn(("room_prices", {"checkIn": "2026-12-11", "checkOut": "2026-12-13"})),
        ModelTurn(Stop.DONE, json.dumps({"text": "**₹12,000** a night that weekend."})),
    )
    app.dependency_overrides[get_chat_model] = lambda: model
    assert answer(client, "Price for this weekend?") == "₹12,000 a night that weekend."
    system = model.requests[0]["system"]
    assert '"id":"htl_cliff"' in system[1].replace(" ", "")
    results = model.requests[1]["conversation"][-1]
    assert isinstance(results, ToolResults)
    rooms = json.loads(results.results[0].content)["rooms"]
    double = next(r for r in rooms if r["id"] == "rm_cliff_double")
    assert (double["pricePerNight"], double["availability"]) == (12000, "available")


async def test_falls_back_when_the_model_fails() -> None:
    catalogue = CatalogueService(make_catalogue(), BASE_URL)
    model = FakeModel(AiProviderError("down"))
    service = HotelAskService(catalogue, MemoryDocuments(), "htl_cliff", TODAY, model)
    question = [ChatMessage.model_validate({"role": "user", "text": "check-out time?"})]
    reply = await service.reply(question)
    assert reply.text == "Check-in is from 14:00 and check-out is by 11:00."
