"""Questions about one hotel, from its details page (POST /hotels/{id}/ask).

With a model (Claude or Gemini), the hotel's facts are in the prompt (its listing,
newest guest reviews, 360° photos and 3D rooms, and the offers that apply), and tools
price its rooms and whole stays for given dates, so every answer comes from our data. Without one,
or when it fails or is too slow, answers are put together here from the same facts
for the questions people usually ask: times, rooms, prices, amenities, cancellation,
location and rules. It answers about this hotel only and never books anything.
"""

import asyncio
import json
import logging
import re
from datetime import date
from typing import Any

from pydantic import ValidationError

from app.core.config import TaxSlab, settings
from app.core.documents import Documents
from app.core.errors import ApiError
from app.features.ai_assistant import knowledge
from app.features.ai_assistant.planner import AMENITY_LABELS, AMENITY_WORDS
from app.features.ai_assistant.schemas import ChatMessage, ChatReply, ChatRole
from app.features.ai_assistant.service import (
    MAX_TOOL_ROUNDS,
    REPLY_DEADLINE_SECONDS,
    StayInput,
    ToolInputError,
    plain_text,
)
from app.features.hotel_details.schemas import HotelDetails
from app.features.hotel_details.service import CatalogueService
from app.integrations.ai.provider import (
    AiProviderError,
    ChatModel,
    Entry,
    Said,
    Stop,
    ToolResult,
    ToolResults,
    ToolSpec,
)
from app.schemas.common import Amenity

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are the assistant on one hotel's page in Travel Verse, an app for booking hotels in \
India. Answer questions about this hotel only, from the facts below.

Facts: everything you say about the hotel must come from the facts or the tools. If \
they don't cover something (pets, early check-in, food menus and so on), say the \
listing doesn't say and suggest asking the hotel after booking. Never guess.

Prices: whole Indian rupees for one room for one night, written like ₹4,800. The facts \
give usual prices. For given dates, call room_prices with them as YYYY-MM-DD; today's \
date is given below. For the cost of a whole stay, with an offer code or without, call \
price_stay; don't work it out yourself. Mention an offer from the facts when it fits; \
its code is entered at checkout. A sample 360° photo or 3D room is an example, not this \
hotel's own room: say so.

Limits: you can't book, cancel, hold rooms, apply coupons or see anyone's account. \
Booking happens with the Select room button on this page. For other hotels, suggest the \
app's search or the chat on the home page.

Style: replies appear in a chat bubble on a phone. Plain text only: no Markdown, no \
asterisks, no headings, no links; lines may start with "• ". Answer a simple question in \
one to four sentences. When asked for everything about the hotel, give the full picture \
in up to about 20 short lines: place and rating, rooms with prices and beds, check-in \
and check-out, cancelling, amenities, what guests say, tours, offers, and how to book.

Answer format: JSON with "text", your message."""

REPLY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"text": {"type": "string"}},
    "required": ["text"],
    "additionalProperties": False,
}

TOOLS = [
    ToolSpec(
        name="room_prices",
        description=(
            "This hotel's room types for a stay: price per night for that stay and "
            "whether each is free for it. rooms defaults to 1 and guests to the number "
            "of rooms."
        ),
        parameters={
            "type": "object",
            "properties": {
                "checkIn": {"type": "string", "format": "date", "description": "YYYY-MM-DD"},
                "checkOut": {"type": "string", "format": "date", "description": "YYYY-MM-DD"},
                "rooms": {"type": "integer", "minimum": 1},
                "guests": {"type": "integer", "minimum": 1},
            },
            "required": ["checkIn", "checkOut"],
            "additionalProperties": False,
        },
    ),
    ToolSpec(
        name="price_stay",
        description=(
            "The full price of a stay in one of this hotel's room types, worked out as at "
            "checkout: each night's price, subtotal, the discount of an offer code if "
            "given, taxes and total, with availability and the cancellation terms."
        ),
        parameters={
            "type": "object",
            "properties": {
                "roomId": {"type": "string"},
                "checkIn": {"type": "string", "format": "date", "description": "YYYY-MM-DD"},
                "checkOut": {"type": "string", "format": "date", "description": "YYYY-MM-DD"},
                "rooms": {"type": "integer", "minimum": 1},
                "guests": {"type": "integer", "minimum": 1},
                "offerCode": {"type": "string"},
            },
            "required": ["roomId", "checkIn", "checkOut"],
            "additionalProperties": False,
        },
    ),
]


class _PriceInput(StayInput):
    room_id: str
    offer_code: str | None = None


def _rupees(amount: int) -> str:
    return f"₹{amount:,}"


def _facts(details: HotelDetails) -> dict[str, Any]:
    return details.model_dump(
        mode="json",
        exclude_none=True,
        exclude={"image_url": True, "photos": True, "rooms": {"__all__": {"photos"}}},
    )


class HotelAskService:
    def __init__(
        self,
        catalogue: CatalogueService,
        docs: Documents,
        hotel_id: str,
        today: date,
        model: ChatModel | None,
        deadline_seconds: float = REPLY_DEADLINE_SECONDS,
        tax_slabs: list[TaxSlab] | None = None,
    ) -> None:
        self.catalogue = catalogue
        self.docs = docs
        self.details = catalogue.details(hotel_id, None)  # 404 for a hotel not listed
        self.today = today
        self.model = model
        self.deadline_seconds = deadline_seconds
        self.tax_slabs = settings.room_tax_slabs if tax_slabs is None else tax_slabs

    async def reply(self, messages: list[ChatMessage]) -> ChatReply:
        if self.model is not None:
            try:
                async with asyncio.timeout(self.deadline_seconds):
                    answer = await self._ask_model(self.model, messages)
                if answer is not None:
                    return answer
            except TimeoutError:
                logger.warning("ai_reply_timed_out")
            except AiProviderError:
                pass  # Logged by the provider.
        return ChatReply(text=offline_answer(self.details, messages[-1].text))

    # With a model

    async def _system(self) -> list[str]:
        today = f"{self.today:%A}, {self.today.day} {self.today:%B %Y} ({self.today.isoformat()})"
        hotel = self.catalogue.get_hotel(self.details.id)
        offers = await knowledge.live_offers(self.docs, self.today)
        facts = _facts(self.details) | {
            "guestReviews": await knowledge.guest_reviews(
                self.docs, hotel.id, knowledge.MAX_REVIEWS
            ),
            "tours": await knowledge.tours(self.docs, hotel),
            "offers": [knowledge.offer_fact(o) for o in offers if knowledge.fits(o, hotel)],
        }
        return [
            SYSTEM_PROMPT,
            "The hotel:\n" + json.dumps(facts, ensure_ascii=False),
            f"Today in India is {today}.",
        ]

    @staticmethod
    def _conversation(messages: list[ChatMessage]) -> list[Entry]:
        turns: list[Said] = []
        for message in messages:
            if not turns and message.role is ChatRole.ASSISTANT:
                continue  # the page's greeting
            if turns and turns[-1].role == message.role.value:
                turns[-1] = Said(turns[-1].role, turns[-1].text + "\n\n" + message.text)
            else:
                turns.append(Said(message.role.value, message.text))
        return list(turns)

    async def _ask_model(self, model: ChatModel, messages: list[ChatMessage]) -> ChatReply | None:
        system, conversation = await self._system(), self._conversation(messages)
        for _ in range(MAX_TOOL_ROUNDS + 1):
            turn = await model.complete(
                system=system, conversation=conversation, tools=TOOLS, output_schema=REPLY_SCHEMA
            )
            match turn.stop:
                case Stop.TOOL_USE:
                    conversation.append(turn)
                    results = [await self._tool(c.id, c.name, c.input) for c in turn.tool_calls]
                    conversation.append(ToolResults(results))
                case Stop.PAUSED:
                    conversation.append(turn)
                case Stop.DONE:
                    return self._final(turn.text)
                case Stop.REFUSED:
                    return ChatReply(text="Sorry, I can't help with that. Ask me about this hotel.")
                case _:
                    logger.warning("ai_reply_stopped", extra={"stop": turn.stop})
                    return None
        logger.warning("ai_too_many_tool_rounds")
        return None

    def _final(self, raw: str) -> ChatReply | None:
        raw = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", raw)
        try:
            text = plain_text(str(json.loads(raw)["text"]))
        except (ValueError, KeyError, TypeError):
            logger.warning("ai_reply_not_json")
            return None
        return ChatReply(text=text) if text else None

    async def _tool(self, call_id: str, name: str, raw_input: dict[str, Any]) -> ToolResult:
        try:
            output: dict[str, Any]
            if name == "room_prices":
                stay = StayInput.model_validate(raw_input).stay(self.today)
                output = {"rooms": _facts(self.catalogue.details(self.details.id, stay))["rooms"]}
            elif name == "price_stay":
                args = _PriceInput.model_validate(raw_input)
                stay = args.stay(self.today)
                if stay is None:
                    raise ToolInputError("Give checkIn and checkOut.")
                output = await knowledge.price_stay(
                    self.catalogue,
                    self.docs,
                    hotel_id=self.details.id,
                    room_id=args.room_id,
                    stay=stay,
                    offer_code=args.offer_code,
                    today=self.today,
                    tax_slabs=self.tax_slabs,
                )
            else:
                raise ToolInputError(f"There is no tool called {name}.")
        except ValidationError as exc:
            return ToolResult(call_id, name, f"Invalid input. {exc.errors()}", is_error=True)
        except (ToolInputError, ApiError, LookupError) as exc:
            return ToolResult(call_id, name, str(exc), is_error=True)
        return ToolResult(call_id, name, json.dumps(output, ensure_ascii=False))


# Without a model

_TOPICS: list[tuple[str, str]] = [
    ("times", r"check[- ]?in|check[- ]?out|arriv\w*|depart\w*|what time|timings?"),
    ("prices", r"price\w*|cost\w*|rates?|tariff|how much|cheap\w*|expensive|budget"),
    ("rooms", r"rooms?|beds?|suites?|famil\w*|how many (?:people|guests)|capacity|sleeps?"),
    ("cancel", r"cancel\w*|refund\w*"),
    ("where", r"where|address|locat\w*|how far|distance|directions?|nearby|near"),
    ("rules", r"rules?|polic\w*|pets?|dogs?|smok\w*|id proof|couples?|alcohol|allowed"),
    ("tours", r"360|3d|virtual|tour"),
]


def _matches(words: str, text: str) -> bool:
    return re.search(rf"\b(?:{words})\b", text, re.IGNORECASE) is not None


def offline_answer(hotel: HotelDetails, question: str) -> str:
    """Up to three short answers for what the question asks about."""
    parts: list[str] = []
    asked_amenities = [a for a, words in AMENITY_WORDS.items() if _matches(words, question)]
    if asked_amenities:
        has = [AMENITY_LABELS[a] for a in asked_amenities if a in hotel.amenities]
        lacks = [AMENITY_LABELS[a] for a in asked_amenities if a not in hotel.amenities]
        if has:
            parts.append(f"Yes, {hotel.name} has {_join(has)}.")
        if lacks:
            parts.append(f"The listing doesn't include {_join(lacks)}.")
    for topic, words in _TOPICS:
        if len(parts) >= 3:
            break
        if _matches(words, question):
            parts.append(_ANSWERS[topic](hotel))
    if not parts:
        amenities = _join([AMENITY_LABELS[Amenity(a)] for a in hotel.amenities])
        parts.append(
            f"{hotel.name} is in {hotel.area}, {hotel.city}, rated {hotel.rating} by "
            f"{hotel.review_count:,} guests, with {amenities}. I can tell you about "
            "check-in times, rooms and prices, amenities, cancellation and the location."
        )
    return "\n".join(parts[:3])


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _times(hotel: HotelDetails) -> str:
    return f"Check-in is from {hotel.check_in_time} and check-out is by {hotel.check_out_time}."


def _prices(hotel: HotelDetails) -> str:
    rooms = sorted(hotel.rooms, key=lambda r: r.price_per_night)
    listed = "; ".join(f"{r.name} {_rupees(r.price_per_night)}" for r in rooms)
    return (
        f"Usual prices per room per night: {listed}. Pick your dates on this page for "
        "the exact price."
    )


def _rooms(hotel: HotelDetails) -> str:
    listed = "; ".join(f"{r.name}: {r.beds}, up to {r.max_guests} guests" for r in hotel.rooms)
    return f"Rooms here: {listed}."


def _cancel(hotel: HotelDetails) -> str:
    policies = dict.fromkeys(f"{r.name}: {r.cancellation_policy}" for r in hotel.rooms)
    return " ".join(policies)


def _where(hotel: HotelDetails) -> str:
    return f"{hotel.name} is at {hotel.address}. The map on this page shows the spot."


def _rules(hotel: HotelDetails) -> str:
    if not hotel.policies:
        return "The listing has no house rules; please ask the hotel after booking."
    return "House rules: " + " ".join(hotel.policies)


def _tours(hotel: HotelDetails) -> str:
    kinds = [k for k, on in (("360° photos", hotel.has360), ("3D rooms", hotel.has3d)) if on]
    if not kinds:
        return "This hotel hasn't added 360° photos or 3D rooms yet."
    return f"This hotel has {_join(kinds)}: open them from the photos on this page."


_ANSWERS = {
    "times": _times,
    "prices": _prices,
    "rooms": _rooms,
    "cancel": _cancel,
    "where": _where,
    "rules": _rules,
    "tours": _tours,
}
