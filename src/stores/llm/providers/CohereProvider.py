"""Provide text generation and embeddings through Cohere's v2 API."""

import logging

from cohere import ClientV2

from ..LLMEnums import CohereEnums
from ..LLMinterface import LLMInterface


class CohereProvider(LLMInterface):
    """Generate text with Cohere Chat and vectors with Cohere Embed v2."""

    def __init__(
        self,
        api_key: str,
        api_url: str | None = None,
        default_input_max_characters: int = 1000,
        default_output_max_tokens: int = 1000,
        default_generation_temperature: float = 0.1,
    ):
        self.default_input_max_characters = default_input_max_characters
        self.default_output_max_tokens = default_output_max_tokens
        self.default_generation_temperature = default_generation_temperature
        self.generation_model: str | None = None
        self.embedding_model: str | None = None
        self.embedding_size: int | None = None
        self.client = ClientV2(api_key=api_key, base_url=api_url)
        self.logger = logging.getLogger(__name__)

    def set_generation_model(self, model_id: str) -> None:
        self.generation_model = model_id

    def set_embedding_model(self, model_id: str, embedding_size: int) -> None:
        self.embedding_model = model_id
        self.embedding_size = embedding_size

    def generate_text(
        self,
        prompt: str,
        chat_history: list[dict],
        max_output_tokens: int | None = None,
        temperature: float | None = None,
    ) -> str | None:
        if not self.generation_model:
            self.logger.error("Cohere generation model is not set.")
            return None

        if max_output_tokens is None:
            max_output_tokens = self.default_output_max_tokens
        if temperature is None:
            temperature = self.default_generation_temperature

        user_message = self.construct_prompt(prompt, role=CohereEnums.USER.value)
        messages = [*chat_history, user_message]
        response = self.client.chat(
            model=self.generation_model,
            messages=messages,
            max_tokens=max_output_tokens,
            temperature=temperature,
        )

        content = response.message.content or []
        reply = "".join(block.text for block in content if block.type == CohereEnums.TEXT.value)
        if not reply:
            self.logger.error("Cohere returned no text in the chat response.")
            return None

        chat_history.append(user_message)
        return reply

    def embed_text(self, text: str, document_type: str | None = None) -> list[float] | None:
        """Use Cohere's document or query mode for retrieval embeddings."""
        if not self.embedding_model:
            self.logger.error("Cohere embedding model is not set.")
            return None

        input_type = document_type or CohereEnums.SEARCH_DOCUMENT.value
        input_type = {
            "document": CohereEnums.SEARCH_DOCUMENT.value,
            "query": CohereEnums.SEARCH_QUERY.value,
        }.get(input_type, input_type)

        request_options = {}
        supports_custom_size = self.embedding_model.startswith(("embed-v4.", "embed-v5."))
        if supports_custom_size and self.embedding_size is not None:
            request_options["output_dimension"] = self.embedding_size

        response = self.client.embed(
            model=self.embedding_model,
            texts=[text],
            input_type=input_type,
            embedding_types=[CohereEnums.FLOAT.value],
            **request_options,
        )
        vectors = response.embeddings.float_
        if not vectors or not vectors[0]:
            self.logger.error("Cohere returned no embedding for the supplied text.")
            return None
        return self._validate_embedding_size(vectors[0], self.embedding_size)

    def construct_prompt(self, prompt: str, role: str) -> dict[str, str]:
        content = prompt[:self.default_input_max_characters].strip()
        return {"role": role, "content": content}
