"""Chat through Google's Gemini API. The only module that imports the google-genai SDK."""

import logging
from typing import Any

import httpx2
from google import genai
from google.genai import errors, types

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

# Google's suggestion for new projects, with a free tier.
DEFAULT_MODEL = "gemini-3.5-flash-lite"

_LEVELS = {
    "low": types.ThinkingLevel.LOW,
    "medium": types.ThinkingLevel.MEDIUM,
    "high": types.ThinkingLevel.HIGH,
}

_REFUSALS = {
    types.FinishReason.SAFETY,
    types.FinishReason.PROHIBITED_CONTENT,
    types.FinishReason.BLOCKLIST,
    types.FinishReason.SPII,
    types.FinishReason.RECITATION,
}


def _content(entry: Entry) -> types.Content:
    match entry:
        case Said(role, text):
            role_name = "user" if role == "user" else "model"
            return types.Content(role=role_name, parts=[types.Part(text=text)])
        case ModelTurn():
            # The model's own content, unchanged: it carries the thought signatures
            # Gemini requires back during function calling.
            native: types.Content = entry.native
            return native
        case ToolResults(results):
            parts = [
                types.Part.from_function_response(
                    name=result.name,
                    response={"error" if result.is_error else "result": result.content},
                    id=result.call_id or None,
                )
                for result in results
            ]
            return types.Content(role="user", parts=parts)


class GeminiChatModel:
    def __init__(self, *, api_key: str, model: str, effort: Effort) -> None:
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=int(REQUEST_TIMEOUT_SECONDS * 1000)),
        ).aio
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
        config = types.GenerateContentConfig(
            system_instruction="\n\n".join(system),
            tools=[
                types.Tool(
                    function_declarations=[
                        types.FunctionDeclaration(
                            name=t.name,
                            description=t.description,
                            parameters_json_schema=t.parameters,
                        )
                        for t in tools
                    ]
                )
            ],
            # We run the tools ourselves, with our own checks and round limit.
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            response_mime_type="application/json",
            response_json_schema=output_schema,
            thinking_config=types.ThinkingConfig(thinking_level=_LEVELS[self._effort]),
            max_output_tokens=MAX_OUTPUT_TOKENS,
        )
        try:
            response = await self._client.models.generate_content(
                model=self._model,
                contents=[_content(entry) for entry in conversation],
                config=config,
            )
        except errors.ClientError as exc:
            # 4xx: a bad key, an unknown model, a rejected request or the free quota
            # used up (429 RESOURCE_EXHAUSTED).
            logger.error("gemini_request_rejected: %s %s", exc.code, exc.message)
            raise AiProviderError(str(exc)) from exc
        except (errors.APIError, httpx2.HTTPError) as exc:
            logger.warning("gemini_request_failed", exc_info=exc)
            raise AiProviderError(str(exc)) from exc

        if not response.candidates:
            # The prompt itself was blocked.
            return ModelTurn(Stop.REFUSED, "")
        candidate = response.candidates[0]
        content = candidate.content or types.Content(role="model", parts=[])
        parts = content.parts or []
        text = "".join(p.text for p in parts if p.text and not p.thought)
        calls = [
            ToolCall(
                p.function_call.id or "", p.function_call.name or "", p.function_call.args or {}
            )
            for p in parts
            if p.function_call
        ]
        if calls:
            stop = Stop.TOOL_USE
        elif candidate.finish_reason == types.FinishReason.STOP:
            stop = Stop.DONE
        elif candidate.finish_reason in _REFUSALS:
            stop = Stop.REFUSED
        elif candidate.finish_reason == types.FinishReason.MAX_TOKENS:
            stop = Stop.CUT_OFF
        else:
            stop = Stop.OTHER
        return ModelTurn(stop, text, calls, content)
