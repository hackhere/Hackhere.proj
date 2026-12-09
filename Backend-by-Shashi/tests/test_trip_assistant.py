"""The chat as a trip planner: what its tools tell the model about reviews, tours, offers
and the price of whole stays, and the same facts on a hotel's page."""

import json
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import pytest

from app.core.config import TaxSlab
from app.core.documents import MemoryDocuments
from app.features.ai_assistant.hotel_ask import HotelAskService
from app.features.ai_assistant.schemas import ChatMessage
from app.features.ai_assistant.service import ChatService
from app.features.hotel_details.service import CatalogueService, validate_stay
from app.features.offers.repository import OfferRecord, save_offer
from app.features.reviews.repository import ReviewRecord, save_review
from app.features.room_booking.service import BookingService
from app.features.tours.repository import TourRecord, TourStatus, save_tour
from app.integrations.ai.provider import ModelTurn, Stop, ToolResult, ToolResults
from tests.conftest import BASE_URL, NOW, TODAY, make_catalogue
from tests.test_chat import FakeModel, final, tool_turn

# Today in the tests is Monday 7 December 2026.
SLABS = [TaxSlab(up_to_paise=750_000, percent=Decimal(5)), TaxSlab(percent=Decimal(18))]
OFFER = OfferRecord(
    code="GOA15",
    title="Goa winter",
    benefit="15% off, up to ₹2,000",
    terms="Stays in Goa.",
    image="demo/offer.png",
    starts_on=TODAY - timedelta(days=10),
    ends_on=TODAY + timedelta(days=30),
    percent_off=15,
    max_discount_paise=200_000,
    cities=("Goa",),
)


def review(n: int, **fields: Any) -> ReviewRecord:
    defaults: dict[str, Any] = {
        "id": f"rev_{n}",
        "booking_id": f"b{n}",
        "hotel_id": "htl_cliff",
        "uid": f"u{n}",
        "author_name": "Asha R.",
        "rating": 5,
        "text": f"Review {n}.",
        "stayed_in": "2026-11",
        "created_at": NOW - timedelta(days=n),
    }
    return ReviewRecord(**(defaults | fields))


def tour(id: str, **fields: Any) -> TourRecord:
    defaults: dict[str, Any] = {
        "id": id,
        "hotel_id": "htl_cliff",
        "kind": "panorama",
        "title": "The terrace",
        "file": "demo/tours/x.jpg",
        "content_type": "image/jpeg",
        "size_bytes": 1,
        "poster": "demo/tours/x-poster.jpg",
        "status": TourStatus.APPROVED,
        "created_at": NOW,
    }
    return TourRecord(**(defaults | fields))


@pytest.fixture
async def docs() -> MemoryDocuments:
    store = MemoryDocuments()
    for n in range(1, 6):
        await save_review(store, review(n))
    await save_review(store, review(9, text=""))  # a rating only: not listed
    await save_review(store, review(0, text="Rude words.", hidden=True))
    await save_review(store, review(10, hotel_id="htl_hut", text="Hut review."))
    await save_tour(store, tour("t1"))
    await save_tour(
        store, tour("t2", kind="model", title="Double room", room_id="rm_cliff_double", sample=True)
    )
    await save_tour(store, tour("t3", status=TourStatus.PENDING))
    await save_offer(store, OFFER)
    await save_offer(store, replace(OFFER, code="BLR500", cities=("Bangalore",)))
    await save_offer(store, replace(OFFER, code="OLD", ends_on=TODAY - timedelta(days=1)))
    return store


def chat(docs: MemoryDocuments, model: FakeModel) -> ChatService:
    catalogue = CatalogueService(make_catalogue(), BASE_URL)
    return ChatService(catalogue, docs, TODAY, model, 5.0, tax_slabs=SLABS)


def ask(text: str) -> list[ChatMessage]:
    return [ChatMessage.model_validate({"role": "user", "text": text})]


def results(model: FakeModel, request: int) -> list[ToolResult]:
    entry = model.requests[request]["conversation"][-1]
    assert isinstance(entry, ToolResults)
    found: list[ToolResult] = entry.results
    return found


def output(result: ToolResult) -> Any:
    assert not result.is_error, result.content
    return json.loads(result.content)


async def test_hotel_details_have_reviews_tours_and_offers(docs: MemoryDocuments) -> None:
    model = FakeModel(
        tool_turn(("get_hotel_details", {"hotelId": "htl_cliff"})),
        final("Cliff Resort has everything.", ["htl_cliff"]),
    )
    reply = await chat(docs, model).reply(ask("Tell me everything about Cliff Resort"))
    assert [h.id for h in reply.hotels] == ["htl_cliff"]

    [result] = results(model, 1)
    details = output(result)
    assert details["name"] == "Cliff Resort" and details["checkInTime"] == "14:00"
    # The three newest written reviews that guests can see.
    assert [r["text"] for r in details["guestReviews"]] == ["Review 1.", "Review 2.", "Review 3."]
    assert details["tours"] == [
        {"kind": "360° photo", "title": "The terrace"},
        {
            "kind": "3D room",
            "title": "Double room",
            "room": "Sea Double",
            "sample": "an example of the kind of room, not a picture of this hotel",
        },
    ]
    # Live offers for Goa only: not Bangalore's, not the ended one.
    assert [o["code"] for o in details["offers"]] == ["GOA15"]
    assert details["offers"][0]["endsOn"] == "2027-01-06"


async def test_reviews_and_offers(docs: MemoryDocuments) -> None:
    model = FakeModel(
        tool_turn(
            ("get_hotel_reviews", {"hotelId": "htl_cliff"}),
            ("list_offers", {}),
            ("get_hotel_reviews", {"hotelId": "htl_nope"}),
        ),
        final("Guests love it.", []),
    )
    await chat(docs, model).reply(ask("What do guests say? Any offers?"))

    # All three calls of one turn are answered, in order.
    reviews, offers, unknown = results(model, 1)
    found = output(reviews)
    assert (found["hotel"], found["reviewCount"]) == ("Cliff Resort", 2000)
    assert len(found["reviews"]) == 5
    assert found["reviews"][0] == {
        "rating": 5,
        "text": "Review 1.",
        "stayedIn": "2026-11",
        "by": "Asha R.",
    }
    assert [(o["code"], o.get("cities")) for o in output(offers)["offers"]] == [
        ("BLR500", ["Bangalore"]),
        ("GOA15", ["Goa"]),
    ]
    assert unknown.is_error and "isn't listed" in unknown.content


async def test_price_stay_matches_a_real_quote(docs: MemoryDocuments) -> None:
    stay = {"checkIn": "2026-12-11", "checkOut": "2026-12-14", "rooms": 2, "guests": 3}
    model = FakeModel(
        tool_turn(
            ("price_stay", {"hotelId": "htl_cliff", "roomId": "rm_cliff_double", **stay}),
            (
                "price_stay",
                {
                    "hotelId": "htl_cliff",
                    "roomId": "rm_cliff_double",
                    **stay,
                    "offerCode": " goa15 ",
                },
            ),
            ("price_stay", {"hotelId": "htl_brick", "roomId": "rm_brick", "offerCode": "GOA15"}),
            ("price_stay", {"hotelId": "htl_cliff", "roomId": "rm_nope", **stay}),
        ),
        final("Three nights come to about ₹70,000.", ["htl_cliff"]),
    )
    await chat(docs, model).reply(ask("How much for Fri to Mon, two rooms?"))
    plain, offered, no_dates, no_room = results(model, 1)

    # The same stay quoted at checkout.
    catalogue = CatalogueService(make_catalogue(), BASE_URL)
    booking = BookingService(docs, catalogue, now=NOW, today=TODAY, tax_slabs=SLABS)
    span = validate_stay(date(2026, 12, 11), date(2026, 12, 14), 2, 3, TODAY)
    quoted = await booking.quote("u1", "htl_cliff", "rm_cliff_double", span, "GOA15")

    priced = output(offered)
    assert priced["nights"] == [
        {"date": "2026-12-11", "pricePerRoom": 12000},
        {"date": "2026-12-12", "pricePerRoom": 12000},
        {"date": "2026-12-13", "pricePerRoom": 10000},
    ]
    assert (priced["subtotal"], priced["offer"], priced["taxes"], priced["total"]) == (
        quoted.price.subtotal_paise // 100,
        {"code": "GOA15", "discount": quoted.price.discount_paise // 100},
        quoted.price.taxes_paise // 100,
        quoted.price.total_paise // 100,
    )
    assert priced["availability"] == "available" and priced["refundable"] is True
    assert output(plain)["total"] > priced["total"]

    assert no_dates.is_error and "checkIn" in no_dates.content
    assert no_room.is_error and "rm_nope" in no_room.content


async def test_an_offer_that_does_not_apply(docs: MemoryDocuments) -> None:
    model = FakeModel(
        tool_turn(
            (
                "price_stay",
                {
                    "hotelId": "htl_brick",
                    "roomId": "rm_brick",
                    "checkIn": "2026-12-14",
                    "checkOut": "2026-12-15",
                    "offerCode": "GOA15",
                },
            )
        ),
        final("That code is for Goa.", []),
    )
    await chat(docs, model).reply(ask("Can I use GOA15 in Bangalore?"))
    [result] = results(model, 1)
    priced = output(result)
    assert priced["offer"] == {
        "code": "GOA15",
        "notApplied": "This offer doesn't apply to this hotel.",
    }
    assert priced["total"] == priced["subtotal"] + priced["taxes"]


async def test_the_hotel_page_knows_reviews_tours_and_offers(docs: MemoryDocuments) -> None:
    catalogue = CatalogueService(make_catalogue(), BASE_URL)
    model = FakeModel(
        tool_turn(
            (
                "price_stay",
                {
                    "roomId": "rm_cliff_double",
                    "checkIn": "2026-12-14",
                    "checkOut": "2026-12-16",
                    "offerCode": "GOA15",
                },
            )
        ),
        ModelTurn(Stop.DONE, json.dumps({"text": "Two nights come to ₹18,000 with GOA15."})),
    )
    service = HotelAskService(catalogue, docs, "htl_cliff", TODAY, model, tax_slabs=[])
    reply = await service.reply(ask("Two nights from Monday with GOA15?"))
    assert reply.text == "Two nights come to ₹18,000 with GOA15."

    facts = json.loads(model.requests[0]["system"][1].removeprefix("The hotel:\n"))
    assert len(facts["guestReviews"]) == 5
    assert [t["title"] for t in facts["tours"]] == ["The terrace", "Double room"]
    assert [o["code"] for o in facts["offers"]] == ["GOA15"]

    [result] = results(model, 1)
    priced = output(result)
    # ₹10,000 a night for two nights, less 15% capped at ₹2,000; no taxes set.
    assert (priced["subtotal"], priced["offer"]["discount"], priced["total"]) == (
        20000,
        2000,
        18000,
    )
