"""The Claude and Gemini adapters, with each SDK's request call replaced: what they send,
how they read the reply, and how they report failures. No network."""

from typing import Any

import anthropic
import httpx  # the HTTP library of the Anthropic SDK version in use, for its error type
import pytest
from anthropic.types import Message
from google.genai import errors
from google.genai import types as gtypes
from pydantic import SecretStr

from app.core.config import settings
from app.deps import get_chat_model
from app.integrations.ai.claude import ClaudeChatModel
from app.integrations.ai.gemini import GeminiChatModel
from app.integrations.ai.provider import (
    AiProviderError,
    ModelTurn,
    Said,
    Stop,
    ToolCall,
    ToolResult,
    ToolResults,
    ToolSpec,
)

TOOL = ToolSpec("search_hotels", "Search.", {"type": "object", "properties": {}})
SCHEMA = {"type": "object", "properties": {"text": {"type": "string"}}}


def history(native: Any) -> list[Any]:
    return [
        Said("user", "Goa?"),
        ModelTurn(Stop.TOOL_USE, "", [ToolCall("call_1", "search_hotels", {})], native),
        ToolResults(
            [
                ToolResult("call_1", "search_hotels", '{"hotels": []}'),
                ToolResult("call_2", "search_hotels", "Bad input.", is_error=True),
            ]
        ),
    ]


# Claude


def claude_message(**fields: Any) -> Message:
    return Message.model_validate(
        {
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": "claude-opus-5-5",
            "stop_sequence": None,
            "usage": {"input_tokens": 1, "output_tokens": 1},
            **fields,
        }
    )


@pytest.fixture
def claude(monkeypatch: pytest.MonkeyPatch) -> tuple[ClaudeChatModel, dict[str, Any]]:
    model = ClaudeChatModel(api_key="test-key", model="claude-opus-5-5", effort="low")
    sent: dict[str, Any] = {}
    reply = claude_message(
        stop_reason="tool_use",
        content=[
            {"type": "thinking", "thinking": "...", "signature": "sig"},
            {"type": "text", "text": "Let me look."},
            {"type": "tool_use", "id": "tu_1", "name": "search_hotels", "input": {"x": 1}},
        ],
    )

    async def create(**request: Any) -> Message:
        sent.update(request)
        return reply

    monkeypatch.setattr(model._client.messages, "create", create)
    return model, sent


async def test_claude_request_and_reply(claude: tuple[ClaudeChatModel, dict[str, Any]]) -> None:
    model, sent = claude
    turn = await model.complete(
        system=["stable", "today"],
        conversation=history(["earlier blocks"]),
        tools=[TOOL],
        output_schema=SCHEMA,
    )

    assert turn.stop is Stop.TOOL_USE
    assert turn.text == "Let me look."
    assert turn.tool_calls == [ToolCall("tu_1", "search_hotels", {"x": 1})]
    assert [block.type for block in turn.native] == ["thinking", "text", "tool_use"]

    assert sent["model"] == "claude-opus-5-5"
    assert sent["system"] == [{"type": "text", "text": "stable"}, {"type": "text", "text": "today"}]
    assert sent["messages"] == [
        {"role": "user", "content": "Goa?"},
        {"role": "assistant", "content": ["earlier blocks"]},
        {
            "role": "user",
            "content": [
                {"type": "tool_result", "tool_use_id": "call_1", "content": '{"hotels": []}'},
                {
                    "type": "tool_result",
                    "tool_use_id": "call_2",
                    "content": "Bad input.",
                    "is_error": True,
                },
            ],
        },
    ]
    assert sent["tools"] == [
        {"name": "search_hotels", "description": "Search.", "input_schema": TOOL.parameters}
    ]
    assert sent["thinking"] == {"type": "adaptive"}
    assert sent["output_config"] == {
        "effort": "low",
        "format": {"type": "json_schema", "schema": SCHEMA},
    }


async def test_claude_errors_become_provider_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    model = ClaudeChatModel(api_key="test-key", model="claude-opus-5-5", effort="low")

    async def create(**request: Any) -> Message:
        raise anthropic.APIConnectionError(request=httpx.Request("POST", "https://example.test"))

    monkeypatch.setattr(model._client.messages, "create", create)
    with pytest.raises(AiProviderError):
        await model.complete(system=[], conversation=[], tools=[], output_schema={})


# Gemini


def gemini_response(parts: list[dict[str, Any]], finish: str = "STOP") -> Any:
    return gtypes.GenerateContentResponse.model_validate(
        {"candidates": [{"content": {"role": "model", "parts": parts}, "finish_reason": finish}]}
    )


def fake_gemini(
    monkeypatch: pytest.MonkeyPatch, reply: Any
) -> tuple[GeminiChatModel, dict[str, Any]]:
    model = GeminiChatModel(api_key="test-key", model="gemini-test", effort="low")
    sent: dict[str, Any] = {}

    async def generate_content(**request: Any) -> Any:
        sent.update(request)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(model._client.models, "generate_content", generate_content)
    return model, sent


async def test_gemini_request_and_tool_call(monkeypatch: pytest.MonkeyPatch) -> None:
    reply = gemini_response(
        [
            {"text": "Thinking it over.", "thought": True},
            {"text": "Let me look."},
            {"function_call": {"id": "fc_1", "name": "search_hotels", "args": {"x": 1}}},
        ]
    )
    model, sent = fake_gemini(monkeypatch, reply)
    earlier = gtypes.Content(role="model", parts=[gtypes.Part(text="earlier")])

    turn = await model.complete(
        system=["stable", "today"],
        conversation=history(earlier),
        tools=[TOOL],
        output_schema=SCHEMA,
    )

    assert turn.stop is Stop.TOOL_USE
    assert turn.text == "Let me look."  # thoughts left out
    assert turn.tool_calls == [ToolCall("fc_1", "search_hotels", {"x": 1})]
    assert turn.native is reply.candidates[0].content  # sent back unchanged next time

    assert sent["model"] == "gemini-test"
    user, model_turn, results = sent["contents"]
    assert (user.role, user.parts[0].text) == ("user", "Goa?")
    assert model_turn is earlier
    assert results.role == "user"
    responses = [part.function_response for part in results.parts]
    assert [(r.id, r.name, r.response) for r in responses] == [
        ("call_1", "search_hotels", {"result": '{"hotels": []}'}),
        ("call_2", "search_hotels", {"error": "Bad input."}),
    ]

    config = sent["config"]
    assert config.system_instruction == "stable\n\ntoday"
    [declaration] = config.tools[0].function_declarations
    assert (declaration.name, declaration.parameters_json_schema) == (
        "search_hotels",
        TOOL.parameters,
    )
    assert config.automatic_function_calling.disable is True
    assert (config.response_mime_type, config.response_json_schema) == (
        "application/json",
        SCHEMA,
    )
    assert config.thinking_config.thinking_level == gtypes.ThinkingLevel.LOW


@pytest.mark.parametrize(
    ("finish", "stop"),
    [("STOP", Stop.DONE), ("SAFETY", Stop.REFUSED), ("MAX_TOKENS", Stop.CUT_OFF)],
)
async def test_gemini_finish_reasons(
    monkeypatch: pytest.MonkeyPatch, finish: str, stop: Stop
) -> None:
    model, _ = fake_gemini(monkeypatch, gemini_response([{"text": '{"text": "Hi"}'}], finish))
    turn = await model.complete(system=[], conversation=[], tools=[], output_schema={})
    assert turn.stop is stop


async def test_gemini_blocked_prompt_is_a_refusal(monkeypatch: pytest.MonkeyPatch) -> None:
    blocked = gtypes.GenerateContentResponse.model_validate(
        {"prompt_feedback": {"block_reason": "SAFETY"}}
    )
    model, _ = fake_gemini(monkeypatch, blocked)
    turn = await model.complete(system=[], conversation=[], tools=[], output_schema={})
    assert turn.stop is Stop.REFUSED


async def test_gemini_errors_become_provider_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    quota = errors.ClientError(
        429, {"error": {"code": 429, "message": "Quota used up.", "status": "RESOURCE_EXHAUSTED"}}
    )
    model, _ = fake_gemini(monkeypatch, quota)
    with pytest.raises(AiProviderError):
        await model.complete(system=[], conversation=[], tools=[], output_schema={})


# Choosing the model from settings


@pytest.mark.parametrize(
    ("provider", "key", "expected"),
    [
        ("offline", None, type(None)),
        ("gemini", None, type(None)),  # no key: offline answers, and the log says why
        ("gemini", "test-key", GeminiChatModel),
        ("claude", None, ClaudeChatModel),  # the SDK finds `ant auth login` credentials
    ],
)
def test_model_from_settings(
    monkeypatch: pytest.MonkeyPatch, provider: str, key: str | None, expected: type
) -> None:
    monkeypatch.setattr(settings, "ai_provider", provider)
    monkeypatch.setattr(settings, "gemini_api_key", SecretStr(key) if key else None)
    get_chat_model.cache_clear()
    try:
        assert isinstance(get_chat_model(), expected)
    finally:
        get_chat_model.cache_clear()
