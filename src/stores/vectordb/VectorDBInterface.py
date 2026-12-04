"""Define the operations used by mini-RAG to store and search vectors."""

from abc import ABC, abstractmethod
from typing import Any


class IndexConfigurationError(ValueError):
    """The active index has incompatible vector settings for this rebuild."""


class VectorDBInterface(ABC):
    @abstractmethod
    def connect(self) -> None:
        """Open the vector database client."""
        ...

    @abstractmethod
    def disconnect(self) -> None:
        """Close the client and release its resources."""
        ...

    @abstractmethod
    def is_collection_exists(self, collection_name: str) -> bool:
        """Check whether the named collection exists."""
        ...

    @abstractmethod
    def list_all_collections(self) -> list[str]:
        """Return the names of available collections."""
        ...

    @abstractmethod
    def get_collection_info(self, collection_name: str) -> dict[str, Any]:
        """Return the collection's configuration and point counts."""
        ...

    @abstractmethod
    def delete_collection(self, collection_name: str, *, unpublished_only: bool = False) -> bool:
        """Delete the entire collection and its stored vectors."""
        ...

    @abstractmethod
    def create_collection(
        self, collection_name: str, embedding_size: int, do_reset: bool = False
    ) -> bool:
        """Create a collection or reuse a compatible one unless reset is requested."""
        ...

    @abstractmethod
    def publish_collection(self, name: str, staging_name: str, *, do_reset: bool) -> None:
        """Make a completed staging collection the project's active index."""
        ...

    @abstractmethod
    def insert_one(
        self,
        collection_name: str,
        text: str,
        vector: list[float],
        metadata: dict[str, Any] | None = None,
        record_id: str | int | None = None,
    ) -> str | int:
        """Upsert one vector and return its record ID."""
        ...

    @abstractmethod
    def insert_many(
        self,
        collection_name: str,
        texts: list[str],
        vectors: list[list[float]],
        metadata: list[dict[str, Any] | None] | None = None,
        record_ids: list[str | int | None] | None = None,
        batch_size: int = 50,
    ) -> list[str | int]:
        """Upsert vectors and return their record IDs in input order."""
        ...

    @abstractmethod
    def search_by_vector(
        self, collection_name: str, vector: list[float], limit: int
    ) -> list[dict[str, Any]]:
        """Return the closest records with their text, metadata, and scores."""
        ...
