"""Provide chat and retrieval embeddings through NVIDIA's hosted NIM API."""

from ..LLMEnums import CohereEnums, NvidiaEnums
from .OpenAiProvider import OpenAiProvider


class NvidiaProvider(OpenAiProvider):
    """Use the OpenAI SDK with NVIDIA's hosted NIM endpoints."""

    provider_name = "NVIDIA"
    user_role = NvidiaEnums.USER.value
    output_tokens_parameter = "max_tokens"
    default_api_url = "https://integrate.api.nvidia.com/v1"
    resizable_embedding_models = (
        "nvidia/nemotron-3.5-embed-1b",
        "nvidia/nemotron-3.5-embed-8b",
    )

    def __init__(
        self,
        api_key: str,
        api_url: str | None = None,
        default_input_max_characters: int = 1000,
        default_output_max_tokens: int = 1000,
        default_generation_temperature: float = 0.1,
        request_timeout: float = 60.0,
    ):
        super().__init__(
            api_key=api_key,
            api_url=api_url or self.default_api_url,
            default_input_max_characters=default_input_max_characters,
            default_output_max_tokens=default_output_max_tokens,
            default_generation_temperature=default_generation_temperature,
            request_timeout=request_timeout,
        )

    def embed_text(self, text: str, document_type: str | None = None) -> list[float] | None:
        """Use NVIDIA's passage or query mode for retrieval embeddings."""
        if not self.client:
            self.logger.error("NVIDIA client is not initialized.")
            return None

        if not self.embedding_model:
            self.logger.error("NVIDIA embedding model is not set.")
            return None

        input_type = document_type or NvidiaEnums.PASSAGE.value
        input_type = {
            "document": NvidiaEnums.PASSAGE.value,
            CohereEnums.SEARCH_DOCUMENT.value: NvidiaEnums.PASSAGE.value,
            CohereEnums.SEARCH_QUERY.value: NvidiaEnums.QUERY.value,
        }.get(input_type, input_type)

        request_options = {}
        supports_custom_size = self.embedding_model in self.resizable_embedding_models
        if supports_custom_size and self.embedding_size is not None:
            request_options["dimensions"] = self.embedding_size

        response = self.client.embeddings.create(
            model=self.embedding_model,
            input=[text],
            encoding_format=NvidiaEnums.FLOAT.value,
            extra_body={"input_type": input_type},
            **request_options,
        )
        if not response or not response.data or not response.data[0].embedding:
            self.logger.error("NVIDIA returned no embedding for the supplied text.")
            return None
        return self._validate_embedding_size(response.data[0].embedding, self.embedding_size)
