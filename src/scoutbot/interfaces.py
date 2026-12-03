"""Interfaces: what the core needs, without saying who provides it."""

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field

from scoutbot.schema import Customer, KnowledgeChunk, ModelReply, ToolResult

# Tool name -> function that runs the tool. Called as handler(**tool_input);
# returns the text sent back to the model, or raises LookupError for a tool error.
ToolHandlers = dict[str, Callable[..., str]]


@dataclass(frozen=True)
class Toolset:
    """Everything the triage loop needs to know about tools, in one place."""

    definitions: list[dict]  # sent to the model so it knows which tools exist
    handlers: ToolHandlers  # run in Python when the model calls a tool
    final_tool_name: str  # calling this tool ends the loop with the triage decision


class RepositoryError(Exception):
    """Base error for anything a repository raises."""


class DatabaseUnavailableError(RepositoryError):
    """The database cannot be reached (not running, wrong host or credentials)."""


class CustomerNotFoundError(RepositoryError, LookupError):
    """No customer exists with the requested ID.

    Also a LookupError, so the triage loop reports it to the model as a tool error.
    """


class KnowledgeRepositoryError(RepositoryError):
    """The knowledge base could not be read or written."""


class CustomerRepository(ABC):
    """Somewhere customers can be looked up."""

    @abstractmethod
    def lookup(self, customer_id: str) -> Customer:
        """Return the customer with this ID, or raise CustomerNotFoundError."""


class KnowledgeRepository(ABC):
    """Somewhere knowledge base chunks are stored."""

    @abstractmethod
    def replace_source(self, source: str, chunks: list[KnowledgeChunk]) -> None:
        """Replace all chunks of one file, so storing it again never duplicates."""


class Embedder(ABC):
    """Something that turns texts into vectors of a fixed size."""

    @property
    @abstractmethod
    def dimensions(self) -> int:
        """Length of every vector this embedder returns."""

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return one vector per text, in the same order."""


class Conversation(ABC):
    """One ongoing chat with a model; keeps its history in the provider's own format."""

    @abstractmethod
    def send(self, results: list[ToolResult]) -> ModelReply:
        """Send tool results (none on the first turn) and return the model's next reply."""


class LLMClient(BaseModel):
    """Something that can start a conversation with a model. Subclasses implement start().

    Holds the settings every LLM client has; subclasses only add what is specific
    to their provider.
    """

    model_config = ConfigDict(extra="forbid")

    model: str  # which model to call
    max_tokens: int = Field(default=1024, gt=0)  # upper limit for the reply length

    @abstractmethod
    def start(self, prompt: str, tools: list[dict]) -> Conversation:
        """Open a conversation that begins with this prompt; no model call yet."""
