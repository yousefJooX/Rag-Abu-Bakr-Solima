"""Define available vector database backends."""

from enum import Enum


class VectorDBEnums(Enum):
    """Represent the vector database types used for retrieval."""

    QDRANT = "qdrant"
