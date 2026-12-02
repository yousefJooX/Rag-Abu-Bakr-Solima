"""Define available vector database backends."""

from enum import Enum


class VectorDBEnums(Enum):
    """Represent the vector database types used for retrieval."""

    QDRANT = "qdrant"


class DistanceMethodEnums(Enum):
    """Represent the distance methods used for vector similarity searches."""

    EUCLIDEAN = "euclidean"  # d(A, B) = √Σ(A₁ - B₁)² + (A₂ - B₂)² + ... + (Aₙ - Bₙ)²
    COSINE = "cosine"  # cos(θ) = (A · B) / (||A|| ||B||)
    DOT = "dot"  # A · B = Σ (Aᵢ × Bᵢ)
