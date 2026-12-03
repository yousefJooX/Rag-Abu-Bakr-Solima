"""Provide text generation and embeddings through OpenRouter."""

from .OpenAiProvider import OpenAiProvider


class OpenRouterProvider(OpenAiProvider):
    """Use the OpenAI-compatible API with OpenRouter model IDs."""

    provider_name = "OpenRouter"
    output_tokens_parameter = "max_tokens"
    default_api_url = "https://openrouter.ai/api/v1"
    resizable_embedding_prefixes = ("openai/text-embedding-3-",)
