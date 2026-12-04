"""Connect to a locally served Ollama model through its OpenAI-compatible API."""

from .OpenAiProvider import OpenAiProvider


class OllamaProvider(OpenAiProvider):
    provider_name = "Ollama"
    default_api_url = "http://127.0.0.1:11434/v1"
    output_tokens_parameter = "max_tokens"
