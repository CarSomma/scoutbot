"""Embedding providers: the only place that talks to an embedding library."""

from fastembed import TextEmbedding

from scoutbot.interfaces import Embedder

DEFAULT_MODEL = "BAAI/bge-small-en-v1.5"


class FastEmbedEmbedder(Embedder):
    """Embedder that runs a small model locally with fastembed (no API key needed).

    The model is downloaded once on first use and cached afterwards.
    """

    def __init__(self, model_name: str = DEFAULT_MODEL) -> None:
        """Load the embedding model."""
        self.model = TextEmbedding(model_name)

    @property
    def dimensions(self) -> int:
        """Length of every vector this model returns."""
        return self.model.embedding_size

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return one vector per text, as plain Python floats."""
        return [vector.tolist() for vector in self.model.embed(texts)]
