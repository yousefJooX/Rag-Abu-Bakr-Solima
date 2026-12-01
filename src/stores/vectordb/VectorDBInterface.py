"""Define the operations used by mini-RAG to store and search vectors."""

from abc import ABC, abstractmethod
from typing import Any


class VectorDBInterface(ABC):
    @abstractmethod
    async def connect(self) -> None:
        """Open the vector database client."""
        ...

    @abstractmethod
    async def disconnect(self) -> None:
        """Close the client and release its resources."""
        ...

    @abstractmethod
    async def is_collection_exists(self, collection_name: str) -> bool:
        """Check whether the named collection exists."""
        ...

    @abstractmethod
    async def list_all_collections(self) -> list[str]:
        """Return the names of available collections."""
        ...

    @abstractmethod
    async def get_collection_info(self, collection_name: str) -> dict[str, Any]:
        """Return the collection's configuration and point counts."""
        ...

    @abstractmethod
    async def delete_collection(self, collection_name: str) -> bool:
        """Delete the entire collection and its stored vectors."""
        ...

    @abstractmethod
    async def create_collection(
        self, collection_name: str, embedding_size: int, do_reset: bool = False
    ) -> bool:
        """Create a collection or reuse a compatible one unless reset is requested."""
        ...

    @abstractmethod
    async def insert_one(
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
    async def insert_many(
        self,
        collection_name: str,
        texts: list[str],
        vectors: list[list[float]],
        metadata: list[dict[str, Any] | None] | None = None,
        record_ids: list[str | int] | None = None,
        batch_size: int = 50,
    ) -> list[str | int]:
        """Upsert vectors and return their record IDs in input order."""
        ...

    @abstractmethod
    async def search_by_vector(
        self, collection_name: str, vector: list[float], limit: int
    ) -> list[dict[str, Any]]:
        """Return the closest records with their text, metadata, and scores."""
        ...
