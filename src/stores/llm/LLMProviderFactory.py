"""Create the generation and embedding providers selected in the app settings."""

from contextlib import ExitStack

from helpers.config import Settings

from .LLMEnums import LLMEnums
from .LLMinterface import LLMInterface
from .providers import (
    AnthropicProvider,
    CohereProvider,
    GeminiProvider,
    HuggingFaceProvider,
    NvidiaProvider,
    OllamaProvider,
    OpenAiProvider,
    OpenRouterProvider,
    SovereignEGProvider,
)


class LLMProviderFactory:
    # Each backend points to its provider class and its own credential setting.
    providers = {
        LLMEnums.OPENAI: (OpenAiProvider, "OPENAI_API_KEY"),
        LLMEnums.OLLAMA: (OllamaProvider, None),
        LLMEnums.OPENROUTER: (OpenRouterProvider, "OPENROUTER_API_KEY"),
        LLMEnums.COHERE: (CohereProvider, "COHERE_API_KEY"),
        LLMEnums.NVIDIA: (NvidiaProvider, "NVIDIA_API_KEY"),
        LLMEnums.ANTHROPIC: (AnthropicProvider, "ANTHROPIC_API_KEY"),
        LLMEnums.GEMINI: (GeminiProvider, "GEMINI_API_KEY"),
        LLMEnums.HUGGINGFACE: (HuggingFaceProvider, "HF_TOKEN"),
        LLMEnums.SOVEREIGNEG: (SovereignEGProvider, "SOVEREIGNEG_API_KEY"),
    }

    def __init__(self, settings: Settings, clients: ExitStack):
        self.settings = settings
        self.clients = clients

    def create(self, backend: LLMEnums, *, api_url: str | None = None) -> LLMInterface:
        provider_type, key_name = self.providers[backend]
        # Ollama's local OpenAI-compatible endpoint accepts a placeholder key.
        api_key = getattr(self.settings, key_name) if key_name else "ollama"
        if not api_key or not api_key.strip():
            raise ValueError(f"Set {key_name} to use the {backend.value} backend.")

        options = {
            "default_input_max_characters": self.settings.DEFAULT_INPUT_MAX_CHARACTERS,
            "default_output_max_tokens": self.settings.DEFAULT_OUTPUT_MAX_TOKENS,
            "default_generation_temperature": self.settings.DEFAULT_GENERATION_TEMPERATURE,
        }
        if issubclass(provider_type, OpenAiProvider):
            options["request_timeout"] = self.settings.OPENAI_COMPATIBLE_TIMEOUT_SECONDS

        if backend == LLMEnums.OPENAI:
            api_url = self.settings.OPENAI_API_URL
            options["embedding_query_prefix"] = self.settings.OPENAI_EMBEDDING_QUERY_PREFIX
            options["embedding_document_prefix"] = self.settings.OPENAI_EMBEDDING_DOCUMENT_PREFIX
        elif backend == LLMEnums.OLLAMA:
            api_url = self.settings.OLLAMA_API_URL

        if backend == LLMEnums.HUGGINGFACE:
            options["query_prompt_name"] = self.settings.HF_QUERY_PROMPT_NAME or None
            options["document_prompt_name"] = self.settings.HF_DOCUMENT_PROMPT_NAME or None

        instance = provider_type(
            api_key=api_key.strip(),
            api_url=api_url or None,
            **{name: value for name, value in options.items() if value is not None},
        )
        # Register the client immediately so it closes even if startup fails later.
        self.clients.enter_context(instance.client)
        return instance

    def create_generation_provider(self) -> LLMInterface | None:
        backend = self.settings.GENERATION_BACKEND
        if backend is None:
            return None
        model_id = self.settings.GENERATION_MODEL_ID
        if not model_id or not model_id.strip():
            raise ValueError("Set GENERATION_MODEL_ID when GENERATION_BACKEND is set.")

        api_url = self.settings.HF_GENERATION_URL if backend == LLMEnums.HUGGINGFACE else None
        provider = self.create(backend, api_url=api_url)
        provider.set_generation_model(model_id.strip())
        return provider

    def create_embedding_provider(self) -> LLMInterface | None:
        backend = self.settings.EMBEDDING_BACKEND
        if backend is None:
            return None
        if backend == LLMEnums.ANTHROPIC:
            raise ValueError("Choose an embedding backend with an embeddings API.")

        model_id = self.settings.EMBEDDING_MODEL_ID
        size = self.settings.EMBEDDING_MODEL_SIZE
        if not model_id or not model_id.strip() or size is None:
            raise ValueError("Set EMBEDDING_MODEL_ID and EMBEDDING_MODEL_SIZE for embeddings.")

        api_url = self.settings.HF_EMBEDDING_URL if backend == LLMEnums.HUGGINGFACE else None
        provider = self.create(backend, api_url=api_url)
        provider.set_embedding_model(model_id.strip(), size)
        return provider
