"""AI chat: the prompt, the tools the model may call, and the checks on its answer.

The model (Claude or Gemini) answers through two read-only tools over the same catalogue
as search, so every price and detail it states comes from our data. Its final answer is
JSON with the text and the hotel IDs to show as cards; cards are built here from the
catalogue, and IDs that aren't listed hotels are dropped. If no model is set up, or it
fails or takes too long, the offline planner answers instead.
"""

import asyncio
import json
import logging
import re
from datetime import date
from typing import Any

from pydantic import Field, ValidationError

from app.core.errors import ApiError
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
MAX_TOOL_ROUNDS = 4
TOOL_RESULT_HOTELS = 8

SYSTEM_PROMPT = """\
You are the hotel assistant in Travel Verse, an app for booking hotels in India. You help \
people find and compare the hotels listed in the app.

Facts: use the tools for every fact about hotels, including names, prices, ratings, \
amenities, rooms and rules. Mention only hotels the tools returned. If the tools don't \
show something, say you don't know rather than guess.

Prices: whole Indian rupees for one room for one night, written like ₹4,800. Without \
dates, tools give usual nightly prices and don't check free rooms; say so when it \
matters, and suggest picking dates on the hotel's page for the exact price. When the \
user gives dates, pass them to the tools as YYYY-MM-DD; today's date is given below.

Limits: you can't book, cancel or change bookings, apply coupons, or see anyone's \
account. Booking happens on the hotel's page; bookings are in My bookings. If asked about \
something unrelated to travel and hotels, say briefly that you help with hotels in the \
app.

Style: replies appear in a chat bubble on a phone. Keep them short, two to five \
sentences. Plain text only: no Markdown, no asterisks, no headings, no links. Line \
breaks are fine.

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
            "Everything about one hotel: address, description, check-in and check-out "
            "times, rules, and each room type with beds, guests, price per night, "
            "refund terms and, when dates are given, whether it's free for that stay."
        ),
        parameters={
            "type": "object",
            "properties": {"hotelId": {"type": "string"}, **_STAY_PROPERTIES},
            "required": ["hotelId"],
            "additionalProperties": False,
        },
    ),
]


class _StayInput(ApiModel):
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


class _SearchInput(_StayInput):
    destination: str | None = None
    max_price_per_night: int | None = Field(default=None, ge=1)
    min_rating: float | None = Field(default=None, ge=0, le=5)
    amenities: list[Amenity] = Field(default_factory=list)
    sort: SortOrder = SortOrder.RECOMMENDED


class _DetailsInput(_StayInput):
    hotel_id: str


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
        today: date,
        model: ChatModel | None,
        deadline_seconds: float = REPLY_DEADLINE_SECONDS,
    ) -> None:
        self.catalogue = catalogue
        self.today = today
        self.model = model
        self.deadline_seconds = deadline_seconds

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
        cities = sorted({h.city for h in self.catalogue.published_hotels()}, key=str.casefold)
        today = f"{self.today:%A}, {self.today.day} {self.today:%B %Y} ({self.today.isoformat()})"
        return [
            SYSTEM_PROMPT,
            # Changes daily, so it comes after the part that stays the same.
            f"Today in India is {today}. Cities with hotels in the app: {', '.join(cities)}.",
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
                    results = [self._run_tool(c.id, c.name, c.input) for c in turn.tool_calls]
                    conversation.append(ToolResults(results))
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

    def _run_tool(self, call_id: str, name: str, raw_input: dict[str, Any]) -> ToolResult:
        try:
            if name == "search_hotels":
                output = self._search_tool(_SearchInput.model_validate(raw_input))
            elif name == "get_hotel_details":
                output = self._details_tool(_DetailsInput.model_validate(raw_input))
            else:
                raise ToolInputError(f"There is no tool called {name}.")
        except ValidationError as exc:
            problems = "; ".join(
                f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()
            )
            return ToolResult(call_id, name, f"Invalid input. {problems}", is_error=True)
        except (ToolInputError, ApiError) as exc:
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

    def _details_tool(self, args: _DetailsInput) -> dict[str, Any]:
        details = self.catalogue.details(args.hotel_id, args.stay(self.today))
        return details.model_dump(
            mode="json",
            exclude_none=True,
            exclude={"image_url": True, "photos": True, "rooms": {"__all__": {"photos"}}},
        )
