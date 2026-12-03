"""LLM providers: the only place that talks to a model SDK."""

import logging
from typing import Any, cast

from anthropic import Anthropic
from anthropic.types import Message
from pydantic import ConfigDict

from scoutbot.interfaces import Conversation, LLMClient
from scoutbot.schema import ModelReply, ToolCall, ToolResult

logger = logging.getLogger(__name__)

# How often we resume after Anthropic pauses a long server-tool turn (pause_turn).
MAX_PAUSES = 3


# --- Translation between neutral types and Anthropic's format -----------------


def to_tool_result_block(result: ToolResult) -> dict:
    """Turn our ToolResult into the tool_result block Anthropic expects."""
    block = {
        "type": "tool_result",
        "tool_use_id": result.call_id,
        "content": result.content,
    }
    if result.is_error:
        block["is_error"] = True
    return block


def to_model_reply(response: Message) -> ModelReply:
    """Pick the client-side tool calls out of an Anthropic response."""
    tool_calls = [
        ToolCall(id=block.id, name=block.name, arguments=dict(block.input))
        for block in response.content
        if block.type == "tool_use"
    ]
    return ModelReply(tool_calls=tool_calls, stop_reason=str(response.stop_reason))


def log_response(response: Message) -> None:
    """Log why the model stopped, token usage, and the interesting content blocks."""
    logger.info(
        "stop_reason=%s, tokens in=%d out=%d",
        response.stop_reason,
        response.usage.input_tokens,
        response.usage.output_tokens,
    )
    for block in response.content:
        if block.type == "text":
            logger.debug("Model text: %s", block.text)
        elif block.type == "server_tool_use":
            logger.info("Server tool call : %s(%s)", block.name, block.input)
        elif block.type == "web_fetch_tool_result":
            logger.info("Web fetch result received")


# --- Client and conversation --------------------------------------------------


class AnthropicClient(LLMClient):
    """LLMClient backed by the Anthropic Messages API.

    Inherits `model` and `max_tokens` from LLMClient and only adds the SDK client,
    which is created outside and passed in (composition).
    """

    # Anthropic is not a pydantic type
    model_config = ConfigDict(arbitrary_types_allowed=True)

    sdk: Anthropic

    def start(self, prompt: str, tools: list[dict]) -> Conversation:
        """Open a conversation with Claude that begins with this prompt."""
        return AnthropicConversation(self, prompt, tools)


class AnthropicConversation(Conversation):
    """Conversation backed by the Anthropic Messages API.

    Keeps the full history in Anthropic's format, including server-tool blocks
    (like web_fetch results) that must be sent back unchanged.
    """

    def __init__(self, client: AnthropicClient, prompt: str, tools: list[dict]) -> None:
        """Remember the client and tools, and start the history with the prompt."""
        self.client = client
        self.tools = tools
        self.messages: list[dict] = [{"role": "user", "content": prompt}]

    def send(self, results: list[ToolResult]) -> ModelReply:
        """Append tool results in Anthropic format, call the API, translate the reply."""
        if results:
            blocks = [to_tool_result_block(result) for result in results]
            self.messages.append({"role": "user", "content": blocks})

        response = self.call_api()
        for _ in range(MAX_PAUSES):
            if response.stop_reason != "pause_turn":
                break
            # Anthropic paused mid server-tool work; resend so it resumes.
            response = self.call_api()
        return to_model_reply(response)

    def call_api(self) -> Message:
        """Send the history to Claude once and add its reply to the history."""
        response = self.client.sdk.messages.create(
            model=self.client.model,
            max_tokens=self.client.max_tokens,
            # Our history uses plain dicts; the SDK types them more strictly.
            messages=cast(Any, self.messages),
            tools=cast(Any, self.tools),
            tool_choice={"type": "auto"},
        )
        log_response(response)
        self.messages.append({"role": "assistant", "content": response.content})
        return response
