"""Define provider names and the values used in their API requests."""

from enum import Enum


class LLMEnums(Enum):
    """Identify the configured LLM provider."""

    OPENAI = "openai"
    OLLAMA = "ollama"
    OPENROUTER = "openrouter"
    ANTHROPIC = "anthropic"
    COHERE = "cohere"
    NVIDIA = "nvidia"
    GEMINI = "gemini"
    HUGGINGFACE = "huggingface"
    SOVEREIGNEG = "sovereigneg"


class OpenAIEnums(Enum):
    """Represent the text message roles used with OpenAI Chat Completions."""

    SYSTEM = "system"
    DEVELOPER = "developer"
    USER = "user"
    ASSISTANT = "assistant"


class CohereEnums(Enum):
    """Represent Cohere v2 chat roles, text blocks, and embedding options."""

    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TEXT = "text"
    SEARCH_DOCUMENT = "search_document"
    SEARCH_QUERY = "search_query"
    CLASSIFICATION = "classification"
    CLUSTERING = "clustering"
    FLOAT = "float"


class AnthropicEnums(Enum):
    """Represent Claude conversation roles and text blocks."""

    # The provider sends system instructions in the top-level system field.
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TEXT = "text"


class NvidiaEnums(Enum):
    """Represent NVIDIA NIM chat roles and text retrieval embedding options."""

    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    PASSAGE = "passage"
    QUERY = "query"
    FLOAT = "float"


class GeminiEnums(Enum):
    """Represent Gemini chat roles and embedding tasks."""

    SYSTEM = "system"
    DEVELOPER = "developer"
    USER = "user"
    ASSISTANT = "assistant"
    MODEL = "model"
    RETRIEVAL_DOCUMENT = "RETRIEVAL_DOCUMENT"
    RETRIEVAL_QUERY = "RETRIEVAL_QUERY"
