"""Define the interface callers use to switch LLM providers."""

from abc import ABC, abstractmethod


class LLMInterface(ABC):
    """An abstract base class lists the methods each provider must implement."""

    @abstractmethod
    def set_generation_model(self, model_id: str):
        """Set the generation model to use for text generation."""
        ...

    @abstractmethod
    def set_embedding_model(self, model_id: str, embedding_size: int):
        """Set the embedding model and the vector size expected by the caller."""
        ...

    @abstractmethod
    def generate_text(
        self,
        prompt: str,
        chat_history: list[dict],
        max_output_tokens: int | None = None,
        temperature: float | None = None,
    ) -> str | None:
        """Generate a reply and add the user message to history when text is returned."""
        ...

    @abstractmethod
    def embed_text(self, text: str, document_type: str | None = None) -> list[float] | None:
        """Generate an embedding if the provider supports embeddings."""
        ...

    @abstractmethod
    def construct_prompt(self, prompt: str, role: str) -> dict[str, str]:
        """Build a message with a role and its text content."""
        ...

    def _validate_embedding_size(
        self, embedding: list[float], expected_size: int | None
    ) -> list[float]:
        actual_size = len(embedding)
        if expected_size is not None and actual_size != expected_size:
            raise ValueError(
                f"{type(self).__name__} returned {actual_size} embedding dimensions. "
                f"Expected {expected_size}."
            )
        return embedding
