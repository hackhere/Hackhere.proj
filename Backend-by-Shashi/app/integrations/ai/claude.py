"""Chat through Anthropic's Claude API. The only module that imports the Anthropic SDK."""

import logging
from typing import Any

import anthropic

from app.integrations.ai.provider import (
    MAX_OUTPUT_TOKENS,
    REQUEST_TIMEOUT_SECONDS,
    AiProviderError,
    Effort,
    Entry,
    ModelTurn,
    Said,
    Stop,
    ToolCall,
    ToolResults,
    ToolSpec,
)

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "claude-opus-5-5"

_STOPS = {
    "end_turn": Stop.DONE,
    "tool_use": Stop.TOOL_USE,
    "pause_turn": Stop.PAUSED,
    "refusal": Stop.REFUSED,
    "max_tokens": Stop.CUT_OFF,
}


def _message(entry: Entry) -> dict[str, Any]:
    match entry:
        case Said(role, text):
            return {"role": role, "content": text}
        case ModelTurn():
            return {"role": "assistant", "content": entry.native}
        case ToolResults(results):
            blocks: list[dict[str, Any]] = []
            for result in results:
                block: dict[str, Any] = {
                    "type": "tool_result",
                    "tool_use_id": result.call_id,
                    "content": result.content,
                }
                if result.is_error:
                    block["is_error"] = True
                blocks.append(block)
            return {"role": "user", "content": blocks}


class ClaudeChatModel:
    def __init__(self, *, api_key: str | None, model: str, effort: Effort) -> None:
        options: dict[str, Any] = {"timeout": REQUEST_TIMEOUT_SECONDS, "max_retries": 1}
        if api_key:
            options["api_key"] = api_key
        # Without a key, the SDK finds credentials itself: ANTHROPIC_API_KEY, or a
        # profile from `ant auth login`.
        self._client = anthropic.AsyncAnthropic(**options)
        self._model = model
        self._effort = effort

    async def complete(
        self,
        *,
        system: list[str],
        conversation: list[Entry],
        tools: list[ToolSpec],
        output_schema: dict[str, Any],
    ) -> ModelTurn:
        try:
            # Plain dicts in the documented request shape; the SDK's TypedDicts would
            # add nothing here.
            response = await self._client.messages.create(  # type: ignore[call-overload]
                model=self._model,
                max_tokens=MAX_OUTPUT_TOKENS,
                # Caches the prompt so far, so each round of tool calls reuses it.
                cache_control={"type": "ephemeral"},
                system=[{"type": "text", "text": part} for part in system],
                messages=[_message(entry) for entry in conversation],
                tools=[
                    {"name": t.name, "description": t.description, "input_schema": t.parameters}
                    for t in tools
                ],
                thinking={"type": "adaptive"},
                output_config={
                    "effort": self._effort,
                    "format": {"type": "json_schema", "schema": output_schema},
                },
            )
        except anthropic.AuthenticationError as exc:
            logger.error("claude_auth_failed: check ANTHROPIC_API_KEY or `ant auth login`")
            raise AiProviderError("authentication failed") from exc
        except (anthropic.APIStatusError, anthropic.APIConnectionError) as exc:
            logger.warning("claude_request_failed", exc_info=exc)
            raise AiProviderError(str(exc)) from exc

        text = "".join(block.text for block in response.content if block.type == "text")
        calls = [
            ToolCall(block.id, block.name, dict(block.input))
            for block in response.content
            if block.type == "tool_use"
        ]
        stop = _STOPS.get(response.stop_reason or "", Stop.OTHER)
        return ModelTurn(stop, text, calls, list(response.content))
