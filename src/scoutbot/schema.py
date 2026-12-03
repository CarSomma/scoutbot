"""Schema definitions for support ticket triage and customer lookup."""

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict


class TriageResult(BaseModel):
    """Represents the result of triaging a support ticket."""

    model_config = ConfigDict(
        extra="forbid"
    )  # adds additionalProperties: false (required by strict tools)

    priority: Literal["low", "medium", "high"]
    category: Literal["billing", "technical", "account", "other"]
    suggested_owner: Literal[
        "billing_team", "engineering_support", "account_management", "general_support"
    ]


class LookupCustomerInput(BaseModel):
    """What the model sends: how to identify the customer."""

    model_config = ConfigDict(extra="forbid")

    customer_id: str


class EscalateInput(BaseModel):
    """What the model sends when it wants a human to take over the ticket."""

    model_config = ConfigDict(extra="forbid")

    reason: str


class Customer(BaseModel):
    """What a customer repository's lookup() returns: data from your database."""

    customer_id: str
    plan: Literal["free", "pro", "enterprise"]
    account_age_days: int
    past_refunds_90d: int


# --- Conversation types: how the triage loop and any LLM client talk ----------


@dataclass(frozen=True)
class ToolCall:
    """One tool the model wants us to run."""

    id: str  # the provider's ID, so our answer can point back to this call
    name: str
    arguments: dict


@dataclass(frozen=True)
class ToolResult:
    """Our answer to one ToolCall."""

    call_id: str
    content: str
    is_error: bool = False


@dataclass(frozen=True)
class ModelReply:
    """What the model did in one turn, in provider-neutral terms."""

    tool_calls: list[ToolCall]
    stop_reason: str  # only for logs and error messages


# --- Knowledge base -----------------------------------------------------------


@dataclass(frozen=True)
class KnowledgeChunk:
    """One piece of a knowledge base file, ready to be stored and searched."""

    source: str  # file name, e.g. "billing.md"
    index: int  # position of the chunk inside its file
    content: str
    embedding: list[float]
