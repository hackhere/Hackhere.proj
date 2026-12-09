"""Saved chats (v0.5 proposal, section 6.5): POST /chat saves a signed-in person's
conversation, and /me/chats lists, opens and deletes them."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response

from app.core.documents import MemoryDocuments
from app.features.ai_assistant import history
from tests.conftest import Clock, account


def user(text: str) -> dict[str, Any]:
    return {"role": "user", "text": text}


def chat(
    client: TestClient,
    *messages: dict[str, Any],
    headers: dict[str, str] | None = None,
    chat_id: str | None = None,
) -> Response:
    body: dict[str, Any] = {"messages": list(messages)}
    if chat_id is not None:
        body["chatId"] = chat_id
    return client.post("/api/v1/chat", json=body, headers=headers or {})


def saved(client: TestClient, headers: dict[str, str]) -> list[dict[str, Any]]:
    response = client.get("/api/v1/me/chats", headers=headers)
    assert response.status_code == 200, response.text
    chats: list[dict[str, Any]] = response.json()["chats"]
    return chats


def test_guest_chats_are_not_saved(client: TestClient, docs: MemoryDocuments) -> None:
    response = chat(client, user("Find hotels near the beach"))
    assert response.status_code == 200
    assert response.json()["chatId"] is None
    assert not [path for path in docs._docs if "/chats/" in path]


def test_a_signed_in_chat_is_saved_with_its_hotel_cards(client: TestClient) -> None:
    _, headers = account(client)
    response = chat(client, user("Find hotels near the beach"), headers=headers)
    assert response.status_code == 200
    chat_id = response.json()["chatId"]
    assert chat_id.startswith("chat_")

    assert saved(client, headers) == [
        {
            "id": chat_id,
            "title": "Find hotels near the beach",
            "updatedAt": "2026-12-07T04:30:00Z",
            "messageCount": 2,
        }
    ]
    opened = client.get(f"/api/v1/me/chats/{chat_id}", headers=headers).json()
    question, answer = opened["messages"]
    assert question == {"role": "user", "text": "Find hotels near the beach", "hotels": []}
    assert answer["role"] == "assistant"
    assert answer["text"] == response.json()["reply"]["text"]
    assert answer["hotels"] == response.json()["reply"]["hotels"]
    assert [h["id"] for h in answer["hotels"]] == ["htl_cliff", "htl_hut"]


def test_sending_the_chat_id_continues_the_same_chat(client: TestClient, clock: Clock) -> None:
    _, headers = account(client)
    first = chat(client, user("Find hotels near the beach"), headers=headers).json()
    clock.advance(minutes=5)
    reply = first["reply"]
    second = chat(
        client,
        user("Find hotels near the beach"),
        {"role": "assistant", "text": reply["text"], "hotelIds": ["htl_cliff", "htl_hut"]},
        user("Something cheaper?"),
        headers=headers,
        chat_id=first["chatId"],
    )
    assert second.json()["chatId"] == first["chatId"]

    [summary] = saved(client, headers)
    assert summary["messageCount"] == 4
    assert summary["updatedAt"] == "2026-12-07T04:35:00Z"
    opened = client.get(f"/api/v1/me/chats/{first['chatId']}", headers=headers).json()
    assert [m["text"] for m in opened["messages"]][2] == "Something cheaper?"
    assert opened["title"] == "Find hotels near the beach"


def test_newest_chats_come_first_and_the_greeting_is_left_out(
    client: TestClient, clock: Clock
) -> None:
    _, headers = account(client)
    greeting = {"role": "assistant", "text": "Hi! Where would you like to stay?"}
    older = chat(client, greeting, user("Hotels in Goa"), headers=headers).json()["chatId"]
    clock.advance(hours=1)
    newer = chat(client, user("Hotels in Chennai"), headers=headers).json()["chatId"]

    assert [c["id"] for c in saved(client, headers)] == [newer, older]
    opened = client.get(f"/api/v1/me/chats/{older}", headers=headers).json()
    assert opened["messages"][0]["text"] == "Hotels in Goa"


def test_an_unknown_chat_id_starts_a_new_chat(client: TestClient) -> None:
    _, headers = account(client)
    response = chat(client, user("Hotels in Goa"), headers=headers, chat_id="chat_gone")
    assert response.status_code == 200
    assert response.json()["chatId"] not in (None, "chat_gone")
    assert len(saved(client, headers)) == 1


def test_chats_are_still_there_after_logging_in_again(client: TestClient) -> None:
    _, headers = account(client)
    chat_id = chat(client, user("Hotels in Goa"), headers=headers).json()["chatId"]
    login = client.post(
        "/api/v1/auth/login", json={"email": "asha@example.com", "password": "travel2026"}
    )
    assert login.status_code == 200, login.text
    again = {"Authorization": f"Bearer {login.json()['accessToken']}"}
    assert [c["id"] for c in saved(client, again)] == [chat_id]


def test_people_see_only_their_own_chats(client: TestClient) -> None:
    _, asha = account(client)
    _, ravi = account(client, email="ravi@example.com", phone="9876543211")
    chat_id = chat(client, user("Hotels in Goa"), headers=asha).json()["chatId"]

    assert saved(client, ravi) == []
    response = client.get(f"/api/v1/me/chats/{chat_id}", headers=ravi)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "chat_not_found"
    assert client.delete(f"/api/v1/me/chats/{chat_id}", headers=ravi).status_code == 404
    # Ravi can't add to Asha's chat either: his message starts a chat of his own.
    mine = chat(client, user("And in Chennai?"), headers=ravi, chat_id=chat_id).json()["chatId"]
    assert mine != chat_id
    assert saved(client, asha)[0]["messageCount"] == 2


def test_a_chat_can_be_deleted(client: TestClient) -> None:
    _, headers = account(client)
    chat_id = chat(client, user("Hotels in Goa"), headers=headers).json()["chatId"]
    assert client.delete(f"/api/v1/me/chats/{chat_id}", headers=headers).status_code == 204
    assert saved(client, headers) == []
    assert client.get(f"/api/v1/me/chats/{chat_id}", headers=headers).status_code == 404
    assert client.delete(f"/api/v1/me/chats/{chat_id}", headers=headers).status_code == 404


def test_saved_chats_need_a_login(client: TestClient) -> None:
    assert client.get("/api/v1/me/chats").status_code == 401
    assert client.get("/api/v1/me/chats/chat_x").status_code == 401
    assert client.delete("/api/v1/me/chats/chat_x").status_code == 401


def test_a_bad_token_on_the_chat_is_refused(client: TestClient) -> None:
    response = chat(client, user("Hotels in Goa"), headers={"Authorization": "Bearer nope"})
    assert response.status_code == 401


def test_only_the_newest_chats_are_kept(
    client: TestClient, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(history, "MAX_CHATS", 2)
    _, headers = account(client)
    ids = []
    for city in ("Goa", "Chennai", "Coimbatore"):
        ids.append(chat(client, user(f"Hotels in {city}"), headers=headers).json()["chatId"])
        clock.advance(minutes=1)
    assert [c["id"] for c in saved(client, headers)] == [ids[2], ids[1]]


def test_long_questions_make_short_titles() -> None:
    title = history.title_from("Plan   a trip\nfor " + "x" * 100)
    assert title.startswith("Plan a trip for x")
    assert len(title) == history.TITLE_LENGTH
    assert title.endswith("…")


def test_deleting_the_account_deletes_its_chats(client: TestClient, docs: MemoryDocuments) -> None:
    uid, headers = account(client)
    chat(client, user("Hotels in Goa"), headers=headers)
    assert client.delete("/api/v1/me", headers=headers).status_code == 204
    assert not [path for path in docs._docs if path.startswith(f"users/{uid}/chats")]
