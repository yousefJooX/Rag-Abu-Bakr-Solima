"""Use chat and embedding models served through Hugging Face inference."""

import logging

from huggingface_hub import InferenceClient

from ..LLMEnums import OpenAIEnums
from ..LLMinterface import LLMInterface


class HuggingFaceProvider(LLMInterface):
    """Run a configured model through Inference Providers or a dedicated endpoint."""

    def __init__(
        self,
        api_key: str,
        api_url: str | None = None,
        default_input_max_characters: int = 1000,
        default_output_max_tokens: int = 1000,
        default_generation_temperature: float | None = None,
        query_prompt_name: str | None = None,
        document_prompt_name: str | None = None,
    ):
        if not api_key:
            raise ValueError("Set HF_TOKEN to use the Hugging Face provider.")

        self.api_url = api_url
        self.default_input_max_characters = default_input_max_characters
        self.default_output_max_tokens = default_output_max_tokens
        self.default_generation_temperature = default_generation_temperature
        self.query_prompt_name = query_prompt_name
        self.document_prompt_name = document_prompt_name
        self.generation_model: str | None = None
        self.embedding_model: str | None = None
        self.embedding_size: int | None = None
        self.client = InferenceClient(api_key=api_key, base_url=api_url, timeout=60)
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
            self.logger.error("Hugging Face generation model is not set.")
            return None

        if max_output_tokens is None:
            max_output_tokens = self.default_output_max_tokens
        if temperature is None:
            temperature = self.default_generation_temperature

        user_message = self.construct_prompt(prompt, role=OpenAIEnums.USER.value)
        response = self.client.chat_completion(
            model=self.generation_model,
            messages=[*chat_history, user_message],
            max_tokens=max_output_tokens,
            temperature=temperature,
        )
        reply = response.choices[0].message.content if response.choices else None
        if not reply:
            self.logger.error("Hugging Face returned no text in the chat response.")
            return None

        chat_history.append(user_message)
        return reply

    def embed_text(self, text: str, document_type: str | None = None) -> list[float] | None:
        if not self.embedding_model:
            self.logger.error("Hugging Face embedding model is not set.")
            return None

        is_query = document_type in ("query", "search_query")
        prompt_name = self.query_prompt_name if is_query else self.document_prompt_name
        vector = self.client.feature_extraction(
            model=self.api_url or self.embedding_model,
            text=text,
            prompt_name=prompt_name,
        )
        if vector.size == 0:
            self.logger.error("Hugging Face returned no embedding for the supplied text.")
            return None

        # The API can wrap one vector in a batch, or return a vector for every token.
        if vector.ndim == 2 and len(vector) == 1:
            vector = vector[0]
        if vector.ndim != 1:
            raise ValueError("Hugging Face embedding model must return one vector per input text.")

        return self._validate_embedding_size(vector.tolist(), self.embedding_size)

    def construct_prompt(self, prompt: str, role: str) -> dict[str, str]:
        content = prompt[: self.default_input_max_characters].strip()
        return {"role": role, "content": content}
