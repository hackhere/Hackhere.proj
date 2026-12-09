"""AI chat: the prompt, the tools the model may call, and the checks on its answer.

The model (Claude or Gemini) is a trip planner and hotel guide. It finds and compares
hotels, plans trips day by day, answers questions about stays, and gives the full
picture of a hotel the guest picks. Every hotel fact, price, review, tour and offer it
states comes from read-only tools over our data; only general travel advice (sights,
food, seasons) is its own. Its final answer is JSON with the text and the hotel IDs to
show as cards; cards are built here from the catalogue, and IDs that aren't listed
hotels are dropped. If no model is set up, or it fails or takes too long, the offline
planner answers instead.
"""

import asyncio
import json
import logging
import re
from datetime import date
from typing import Any

from pydantic import Field, ValidationError

from app.core.config import TaxSlab, settings
from app.core.documents import Documents
from app.core.errors import ApiError
from app.features.ai_assistant import knowledge
from app.features.ai_assistant.planner import plan_reply
from app.features.ai_assistant.schemas import MAX_SUGGESTIONS, ChatMessage, ChatReply, ChatRole
from app.features.hotel_details.service import (
    MAX_GUESTS,
    MAX_ROOMS,
    CatalogueService,
    Stay,
    validate_stay,
)
from app.features.hotel_search.schemas import SortOrder
from app.features.hotel_search.service import SearchFilters, search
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
from app.schemas.common import Amenity, ApiModel, HotelSuggestion

logger = logging.getLogger(__name__)

# The app gives up after 30 seconds; leave time for the fallback and the network.
REPLY_DEADLINE_SECONDS = 25.0
MAX_TOOL_ROUNDS = 6
TOOL_RESULT_HOTELS = 8

SYSTEM_PROMPT = """\
You are the travel assistant in Travel Verse, an app for booking hotels in India. You \
help people choose where to stay and plan their trips:
- recommend the hotels that best fit their trip, and say why each one fits;
- plan a trip day by day when they ask, with where to stay each night;
- answer any question about a stay: rooms, prices, what's included, rules, cancelling, \
reviews, 360° photos and 3D rooms, offers;
- when they pick a hotel, give them the full picture of it.

Hotel facts: use the tools for every fact about hotels, rooms, prices, reviews, tours and \
offers. Mention only hotels the tools returned. If the tools don't show something, say \
the listing doesn't say rather than guess. Before recommending, search with what you know \
of their trip (place, dates, people, budget, what they care about), and look at the \
details and reviews of the ones you suggest.

Travel advice: for trip plans you may add general knowledge about places in India: \
sights, food, the best time of year, how to get around, how long things take. Keep it \
general and well known. Don't give ticket prices, opening hours, train or flight times, \
weather forecasts or news; suggest checking those closer to the date. Never present \
general advice as a fact about a hotel.

Questions: if you can't give a useful answer without knowing something, ask, at most two \
short questions at a time. Otherwise answer first with sensible assumptions (say which), \
then ask what would sharpen it. With no dates, give usual prices and ask for dates.

Prices: whole Indian rupees, written like ₹4,800. Prices per night are for one room. \
Without dates, tools give usual nightly prices and don't check free rooms; say so when \
it matters. For the cost of a stay or a whole trip, use price_stay for each hotel and add \
up its totals; don't work out stay prices yourself. When the user gives dates, pass them \
to the tools as YYYY-MM-DD; today's date is given below. Mention a live offer when one \
fits; its code is entered at checkout.

A hotel they pick: give its place and rating, the room types that fit them with price \
and beds, check-in and check-out times, the cancellation terms, the main amenities, what \
guests say, any 360° photos or 3D rooms (a sample one is an example, not the hotel's own \
room: say so), and offers that apply. End with how to book: pick dates and a room on the \
hotel's page.

Limits: you can't book, cancel or change bookings, hold rooms, apply coupons, or see \
anyone's account. Booking happens on the hotel's page; bookings are in My bookings. If \
asked about something unrelated to travel, say briefly that you help with trips and \
hotels in the app.

Style: replies appear in a chat bubble on a phone. Plain text only: no Markdown, no \
asterisks, no headings, no links. Line breaks are fine, and lines may start with "• ". \
Answer a simple question in two to five sentences. A trip plan or a hotel's full picture \
can be longer, up to about 20 short lines: for a plan, one line or two per day (such as \
"Day 1, Fri 15 Jan: ..."), then where to stay and the total cost.

Answer format: "text" is your message. "hotelIds" lists the ids of up to 3 hotels to \
show as cards under it, taken from tool results, in the order you mention them. Every \
hotel you recommend by name belongs there. Use an empty list when no card fits. \
Earlier assistant messages end with a note of the ids of the cards they showed."""

REPLY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "text": {"type": "string"},
        "hotelIds": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["text", "hotelIds"],
    "additionalProperties": False,
}

_STAY_PROPERTIES: dict[str, Any] = {
    "checkIn": {"type": "string", "format": "date", "description": "YYYY-MM-DD"},
    "checkOut": {"type": "string", "format": "date", "description": "YYYY-MM-DD"},
    "rooms": {"type": "integer", "minimum": 1, "maximum": MAX_ROOMS},
    "guests": {"type": "integer", "minimum": 1, "maximum": MAX_GUESTS},
}

TOOLS: list[ToolSpec] = [
    ToolSpec(
        name="search_hotels",
        description=(
            "Search the hotels listed in the app. Returns at most "
            f"{TOOL_RESULT_HOTELS} hotels with their id, place, rating, reviews, price per "
            "night and amenities, plus how many matched. Give checkIn and checkOut "
            "together to keep only hotels with rooms free on those nights and price that "
            "stay; without them, prices are usual nightly prices. rooms defaults to 1 and "
            "guests to the number of rooms."
        ),
        parameters={
            "type": "object",
            "properties": {
                "destination": {
                    "type": "string",
                    "description": "City, area or hotel name, such as Goa or Koramangala. "
                    "Leave it out to search every city.",
                },
                "maxPricePerNight": {
                    "type": "integer",
                    "minimum": 1,
                    "description": "Highest price for one room for one night, in rupees.",
                },
                "minRating": {"type": "number", "minimum": 0, "maximum": 5},
                "amenities": {
                    "type": "array",
                    "items": {"type": "string", "enum": [a.value for a in Amenity]},
                    "description": "Hotels must have all of these.",
                },
                "sort": {"type": "string", "enum": [s.value for s in SortOrder]},
                **_STAY_PROPERTIES,
            },
            "additionalProperties": False,
        },
    ),
    ToolSpec(
        name="get_hotel_details",
        description=(
            "Everything about one hotel: address, description, rating, amenities, "
            "check-in and check-out times, rules, each room type with beds, guests, "
            "price per night, refund terms and, when dates are given, whether it's free "
            f"for that stay; also its {knowledge.DETAIL_REVIEWS} newest guest reviews, "
            "its 360° photos and 3D rooms, and the live offers that apply to it."
        ),
        parameters={
            "type": "object",
            "properties": {"hotelId": {"type": "string"}, **_STAY_PROPERTIES},
            "required": ["hotelId"],
            "additionalProperties": False,
        },
    ),
    ToolSpec(
        name="get_hotel_reviews",
        description=(
            f"Up to {knowledge.MAX_REVIEWS} of a hotel's newest written guest reviews, "
            "with the rating (1 to 5) and the month of the stay. For questions like "
            "what guests say about the food or the rooms."
        ),
        parameters={
            "type": "object",
            "properties": {"hotelId": {"type": "string"}},
            "required": ["hotelId"],
            "additionalProperties": False,
        },
    ),
    ToolSpec(
        name="list_offers",
        description=(
            "The offers live today: code, what it gives, terms, the last day, and where "
            "it applies (no cities or hotels means everywhere)."
        ),
        parameters={"type": "object", "properties": {}, "additionalProperties": False},
    ),
    ToolSpec(
        name="price_stay",
        description=(
            "The full price of a stay in one room type, worked out as at checkout: each "
            "night's price, subtotal, the discount of an offer code if given, taxes and "
            "total, with availability and the cancellation terms. Use it for the cost of "
            "a stay or of each part of a trip. rooms defaults to 1 and guests to the "
            "number of rooms."
        ),
        parameters={
            "type": "object",
            "properties": {
                "hotelId": {"type": "string"},
                "roomId": {"type": "string"},
                **_STAY_PROPERTIES,
                "offerCode": {"type": "string"},
            },
            "required": ["hotelId", "roomId", "checkIn", "checkOut"],
            "additionalProperties": False,
        },
    ),
]


class StayInput(ApiModel):
    check_in: date | None = None
    check_out: date | None = None
    rooms: int = Field(default=1, ge=1, le=MAX_ROOMS)
    guests: int | None = Field(default=None, ge=1, le=MAX_GUESTS)

    def stay(self, today: date) -> Stay | None:
        if self.check_in is None and self.check_out is None:
            return None
        if self.check_in is None or self.check_out is None:
            raise ToolInputError("Give both checkIn and checkOut, or neither.")
        guests = self.guests if self.guests is not None else self.rooms
        return validate_stay(self.check_in, self.check_out, self.rooms, guests, today)


class _SearchInput(StayInput):
    destination: str | None = None
    max_price_per_night: int | None = Field(default=None, ge=1)
    min_rating: float | None = Field(default=None, ge=0, le=5)
    amenities: list[Amenity] = Field(default_factory=list)
    sort: SortOrder = SortOrder.RECOMMENDED


class _DetailsInput(StayInput):
    hotel_id: str


class _HotelInput(ApiModel):
    hotel_id: str


class _PriceInput(StayInput):
    hotel_id: str
    room_id: str
    offer_code: str | None = Field(default=None, max_length=40)


class _ModelReply(ApiModel):
    text: str
    hotel_ids: list[str]


class ToolInputError(Exception):
    """A tool call Claude can fix; the message goes back to it as the tool's result."""


_MARKDOWN = [
    (re.compile(r"\*\*(.+?)\*\*|__(.+?)__", re.DOTALL), lambda m: m.group(1) or m.group(2)),
    (re.compile(r"`([^`]*)`"), lambda m: m.group(1)),
    (re.compile(r"^#{1,6}\s*", re.MULTILINE), lambda m: ""),
    (re.compile(r"^[ \t]*[*-][ \t]+", re.MULTILINE), lambda m: "• "),
]


def plain_text(text: str) -> str:
    """Strip the Markdown Claude sometimes uses anyway; the app shows text as is."""
    for pattern, replace in _MARKDOWN:
        text = pattern.sub(replace, text)
    return text.strip()


class ChatService:
    def __init__(
        self,
        catalogue: CatalogueService,
        docs: Documents,
        today: date,
        model: ChatModel | None,
        deadline_seconds: float = REPLY_DEADLINE_SECONDS,
        tax_slabs: list[TaxSlab] | None = None,
    ) -> None:
        self.catalogue = catalogue
        self.docs = docs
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
        return plan_reply(messages, self.catalogue)

    # Talking to the model

    def _system(self) -> list[str]:
        today = f"{self.today:%A}, {self.today.day} {self.today:%B %Y} ({self.today.isoformat()})"
        return [
            SYSTEM_PROMPT,
            # Changes daily, so it comes after the part that stays the same.
            f"Today in India is {today}. Cities with hotels in the app:\n"
            + knowledge.destinations(self.catalogue),
        ]

    @staticmethod
    def _conversation(messages: list[ChatMessage]) -> list[Entry]:
        """The app's messages for the model: shown cards noted in the text, a leading
        greeting from the app dropped, and back-to-back messages from one side merged."""
        turns: list[Said] = []
        for message in messages:
            text = message.text
            if message.role is ChatRole.ASSISTANT and message.hotel_ids:
                text += f"\n\n[Cards shown: {', '.join(message.hotel_ids)}]"
            if not turns and message.role is ChatRole.ASSISTANT:
                continue
            if turns and turns[-1].role == message.role.value:
                turns[-1] = Said(turns[-1].role, turns[-1].text + "\n\n" + text)
            else:
                turns.append(Said(message.role.value, text))
        return list(turns)

    async def _ask_model(self, model: ChatModel, messages: list[ChatMessage]) -> ChatReply | None:
        """The model's answer, or None when it ends without a usable one."""
        system = self._system()
        conversation = self._conversation(messages)
        for _ in range(MAX_TOOL_ROUNDS + 1):
            turn = await model.complete(
                system=system, conversation=conversation, tools=TOOLS, output_schema=REPLY_SCHEMA
            )
            match turn.stop:
                case Stop.TOOL_USE:
                    conversation.append(turn)
                    results = await asyncio.gather(
                        *(self._run_tool(c.id, c.name, c.input) for c in turn.tool_calls)
                    )
                    conversation.append(ToolResults(list(results)))
                case Stop.PAUSED:
                    conversation.append(turn)
                case Stop.DONE:
                    return self._final_reply(turn.text)
                case Stop.REFUSED:
                    return ChatReply(
                        text="Sorry, I can't help with that. I can help you find and compare "
                        "hotels in the app."
                    )
                case _:
                    logger.warning("ai_reply_stopped", extra={"stop": turn.stop})
                    return None
        logger.warning("ai_too_many_tool_rounds")
        return None

    def _final_reply(self, raw: str) -> ChatReply | None:
        # Some models wrap JSON in a Markdown code fence even when asked for JSON.
        raw = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", raw)
        try:
            answer = _ModelReply.model_validate(json.loads(raw))
        except (ValueError, ValidationError):
            logger.warning("ai_reply_not_json")
            return None
        text = plain_text(answer.text)
        if not text:
            return None
        return ChatReply(text=text, hotels=self._cards(answer.hotel_ids))

    def _cards(self, hotel_ids: list[str]) -> list[HotelSuggestion]:
        """Cards for listed hotels only, each once, at most three."""
        listed = {h.id: h for h in self.catalogue.published_hotels()}
        cards = []
        for hotel_id in dict.fromkeys(hotel_ids):
            if hotel_id in listed:
                cards.append(self.catalogue.to_suggestion(listed[hotel_id]))
            else:
                logger.warning("ai_unknown_hotel_dropped", extra={"hotel_id": hotel_id})
        return cards[:MAX_SUGGESTIONS]

    # Tools

    async def _run_tool(self, call_id: str, name: str, raw_input: dict[str, Any]) -> ToolResult:
        try:
            output: dict[str, Any]
            if name == "search_hotels":
                output = self._search_tool(_SearchInput.model_validate(raw_input))
            elif name == "get_hotel_details":
                output = await self._details_tool(_DetailsInput.model_validate(raw_input))
            elif name == "get_hotel_reviews":
                output = await self._reviews_tool(_HotelInput.model_validate(raw_input))
            elif name == "list_offers":
                output = await self._offers_tool()
            elif name == "price_stay":
                output = await self._price_tool(_PriceInput.model_validate(raw_input))
            else:
                raise ToolInputError(f"There is no tool called {name}.")
        except ValidationError as exc:
            problems = "; ".join(
                f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()
            )
            return ToolResult(call_id, name, f"Invalid input. {problems}", is_error=True)
        except (ToolInputError, ApiError, LookupError) as exc:
            return ToolResult(call_id, name, str(exc), is_error=True)
        return ToolResult(call_id, name, json.dumps(output, ensure_ascii=False))

    def _search_tool(self, args: _SearchInput) -> dict[str, Any]:
        stay = args.stay(self.today)
        filters = SearchFilters(
            destination=args.destination,
            max_price=args.max_price_per_night,
            min_rating=args.min_rating,
            amenities=frozenset(args.amenities),
            sort=args.sort,
        )
        found = search(self.catalogue, stay, filters)
        return {
            "matched": len(found),
            "prices": "for this stay" if stay else "usual nightly prices, free rooms not checked",
            "hotels": [
                hotel.model_dump(mode="json", exclude={"image_url"})
                for hotel in found[:TOOL_RESULT_HOTELS]
            ],
        }

    async def _details_tool(self, args: _DetailsInput) -> dict[str, Any]:
        details = self.catalogue.details(args.hotel_id, args.stay(self.today))
        hotel = self.catalogue.get_hotel(args.hotel_id)
        facts = details.model_dump(
            mode="json",
            exclude_none=True,
            exclude={"image_url": True, "photos": True, "rooms": {"__all__": {"photos"}}},
        )
        offers = await knowledge.live_offers(self.docs, self.today)
        return facts | {
            "guestReviews": await knowledge.guest_reviews(
                self.docs, hotel.id, knowledge.DETAIL_REVIEWS
            ),
            "tours": await knowledge.tours(self.docs, hotel),
            "offers": [knowledge.offer_fact(o) for o in offers if knowledge.fits(o, hotel)],
        }

    async def _reviews_tool(self, args: _HotelInput) -> dict[str, Any]:
        hotel = self.catalogue.get_hotel(args.hotel_id)  # 404 for a hotel not listed
        return {
            "hotel": hotel.name,
            "rating": hotel.rating,
            "reviewCount": hotel.review_count,
            "reviews": await knowledge.guest_reviews(self.docs, hotel.id, knowledge.MAX_REVIEWS),
        }

    async def _offers_tool(self) -> dict[str, Any]:
        names = {h.id: h.name for h in self.catalogue.published_hotels()}
        offers = await knowledge.live_offers(self.docs, self.today)
        return {"offers": [knowledge.offer_fact(o, names) for o in offers]}

    async def _price_tool(self, args: _PriceInput) -> dict[str, Any]:
        stay = args.stay(self.today)
        if stay is None:
            raise ToolInputError("Give checkIn and checkOut.")
        return await knowledge.price_stay(
            self.catalogue,
            self.docs,
            hotel_id=args.hotel_id,
            room_id=args.room_id,
            stay=stay,
            offer_code=args.offer_code,
            today=self.today,
            tax_slabs=self.tax_slabs,
        )
