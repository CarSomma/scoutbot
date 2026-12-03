"""Shared fixtures for the scoutbot tests."""

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from psycopg import Connection
from pydantic import ConfigDict

from scoutbot.db.connection import connect
from scoutbot.db.json_customer_repository import JsonCustomerRepository
from scoutbot.interfaces import (
    Conversation,
    DatabaseUnavailableError,
    Embedder,
    KnowledgeRepository,
    LLMClient,
)
from scoutbot.schema import KnowledgeChunk, ModelReply, ToolResult


class FakeConversation(Conversation):
    """Plays back scripted replies and records the tool results it was sent."""

    def __init__(self, replies: list[ModelReply]) -> None:
        """Keep the replies to hand out, one per send()."""
        self.replies = replies
        self.sent: list[list[ToolResult]] = []

    def send(self, results: list[ToolResult]) -> ModelReply:
        """Record the results and return the next scripted reply."""
        self.sent.append(results)
        return self.replies.pop(0)


class FakeClient(LLMClient):
    """Stands in for the real model: every conversation follows a script.

    A test can then check `client.conversation.sent` to see what the loop sent back.
    """

    # FakeConversation is not a pydantic type
    model_config = ConfigDict(arbitrary_types_allowed=True)

    replies: list[ModelReply]
    conversation: FakeConversation | None = None

    def start(self, prompt: str, tools: list[dict]) -> Conversation:
        """Open a scripted conversation and keep it for inspection."""
        self.conversation = FakeConversation(self.replies)
        return self.conversation


@pytest.fixture
def make_client() -> Callable[[list[ModelReply]], FakeClient]:
    """Build a FakeClient that plays back the given replies."""
    return lambda replies: FakeClient(model="fake", replies=replies)


@pytest.fixture
def customers() -> JsonCustomerRepository:
    """The real JSON repository, loaded with the bundled mock customers."""
    return JsonCustomerRepository("data/mock_customers.json")


# --- Knowledge base -----------------------------------------------------------


class CountingEmbedder(Embedder):
    """Tiny deterministic embedder: [length of text, number of words, 1.0]."""

    @property
    def dimensions(self) -> int:
        """Every vector has three numbers."""
        return 3

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return one small vector per text, computed from its length."""
        return [[float(len(text)), float(len(text.split())), 1.0] for text in texts]


class InMemoryKnowledgeRepository(KnowledgeRepository):
    """Keeps chunks in a dict, keyed by source file."""

    def __init__(self) -> None:
        """Start with no stored chunks."""
        self.chunks: dict[str, list[KnowledgeChunk]] = {}

    def replace_source(self, source: str, chunks: list[KnowledgeChunk]) -> None:
        """Replace the chunks stored for this file."""
        self.chunks[source] = chunks


@pytest.fixture
def embedder() -> CountingEmbedder:
    """A fast, deterministic embedder for tests that don't need a real model."""
    return CountingEmbedder()


@pytest.fixture
def memory_repo() -> InMemoryKnowledgeRepository:
    """An empty in-memory knowledge repository."""
    return InMemoryKnowledgeRepository()


@pytest.fixture
def kb_folder() -> Path:
    """The project's real knowledge base folder."""
    return Path(__file__).parent.parent / "knowledge_base"


@pytest.fixture
def pg_conn() -> Iterator[Connection]:
    """A connection to the docker Postgres; skips the test if it is not running."""
    try:
        conn = connect()
    except DatabaseUnavailableError:
        pytest.skip("Postgres is not running (docker compose up -d)")
    with conn:
        yield conn
