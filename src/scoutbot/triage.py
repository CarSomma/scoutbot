"""The triage loop: talk to the model until it calls the final tool.

Provider-neutral: it only sees ToolCall, ToolResult and ModelReply.
"""

import logging

from scoutbot.interfaces import LLMClient, ToolHandlers, Toolset
from scoutbot.schema import ToolCall, ToolResult, TriageResult

logger = logging.getLogger(__name__)


def run_tool(call: ToolCall, handlers: ToolHandlers) -> ToolResult:
    """Run the tool the model asked for and return our answer to it."""
    handler = handlers.get(call.name)
    if handler is None:  # guard 1: unknown tool → leave
        logger.warning("Model called unknown tool: %s", call.name)
        return ToolResult(call.id, f"Unknown tool: {call.name}", is_error=True)

    try:
        content = handler(**call.arguments)  # e.g. handler(customer_id="1001")
    except LookupError as e:  # guard 2: tool failed → leave
        logger.warning("Tool error (%s): %s", call.name, e)
        return ToolResult(call.id, str(e), is_error=True)

    logger.info("Tool result: %s", content)
    return ToolResult(call.id, content)


def triage_ticket(
    prompt: str, client: LLMClient, toolset: Toolset, max_turns: int = 5
) -> TriageResult:
    """Triage a support ticket and return its priority, category and suggested owner.

    `prompt` is the full first user message (ticket and customer ID already filled in).
    `toolset` holds the tool definitions, their handlers, and the final tool's name.
    """
    conversation = client.start(prompt, toolset.definitions)
    results: list[ToolResult] = []  # nothing to answer on the first turn

    for turn in range(1, max_turns + 1):
        reply = conversation.send(results)
        logger.info("Turn %d/%d done", turn, max_turns)

        for call in reply.tool_calls:
            logger.info("Tool call: %s(%s)", call.name, call.arguments)
            if call.name == toolset.final_tool_name:
                result = TriageResult.model_validate(call.arguments)
                logger.info("Triage done after %d turn(s): %s", turn, result)
                return result

        if not reply.tool_calls:
            raise ValueError(
                f"Model stopped without triaging (stop_reason={reply.stop_reason})"
            )
        if turn == max_turns:
            break  # no turn left to send results back: don't run tools for nothing
        results = [run_tool(call, toolset.handlers) for call in reply.tool_calls]

    raise ValueError("Exceeded maximum number of turns without triaging")
