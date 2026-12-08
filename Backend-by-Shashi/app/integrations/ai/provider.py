"""What the chat service needs from an AI model, whichever company provides it.

The service speaks in the types below. Each provider module (`claude.py`, `gemini.py`)
turns them into its own SDK's request and its reply back into a `ModelTurn`, so the
prompt, tools and checks in the assistant service work the same with either.
"""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Literal, Protocol

# One chat reply can take several requests (one per round of tool calls), so each
# request gets a shorter limit than the app's 30 seconds.
REQUEST_TIMEOUT_SECONDS = 20.0
MAX_OUTPUT_TOKENS = 4096

Effort = Literal["low", "medium", "high"]


class AiProviderError(Exception):
    """The model couldn't be reached or rejected the request; the caller falls back."""


class Stop(StrEnum):
    """Why the model stopped."""

    DONE = "done"  # a final answer
    TOOL_USE = "toolUse"  # wants tool results before going on
    PAUSED = "paused"  # stopped early; send the turn back to let it continue
    REFUSED = "refused"  # declined for safety reasons
    CUT_OFF = "cutOff"  # ran out of output tokens
    OTHER = "other"


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    # JSON Schema for the tool's input object.
    parameters: dict[str, Any]


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    input: dict[str, Any]


@dataclass(frozen=True)
class ModelTurn:
    stop: Stop
    # The text the model wrote, joined.
    text: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    # The reply in the provider's own form. Sent back unchanged when the conversation
    # continues, because it can hold parts the model needs again (such as thinking).
    native: Any = None


@dataclass(frozen=True)
class Said:
    """A message from earlier in the chat."""

    role: Literal["user", "assistant"]
    text: str


@dataclass(frozen=True)
class ToolResult:
    call_id: str
    name: str
    content: str
    is_error: bool = False


@dataclass(frozen=True)
class ToolResults:
    results: list[ToolResult]


Entry = Said | ModelTurn | ToolResults


class ChatModel(Protocol):
    async def complete(
        self,
        *,
        system: list[str],
        conversation: list[Entry],
        tools: list[ToolSpec],
        output_schema: dict[str, Any],
    ) -> ModelTurn:
        """One request. `system` parts go first to last, the stable ones first.
        The final answer must be JSON matching `output_schema`."""
        ...
