"""Provide chat and text embeddings through SovereignEG's inference API."""

from .OpenAiProvider import OpenAiProvider


class SovereignEGProvider(OpenAiProvider):
    """Reuse the OpenAI SDK with SovereignEG's API key and base URL."""

    provider_name = "SovereignEG"
    default_api_url = "https://backend.sovereigneg.com/v1"
    output_tokens_parameter = "max_tokens"
    # Use the model's native vector size, then validate it against project settings.
    resizable_embedding_prefixes = ()
