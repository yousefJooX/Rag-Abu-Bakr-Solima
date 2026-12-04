"""Configure an OpenAI client for the LLM provider interface."""

import logging

from openai import OpenAI

from ..LLMEnums import OpenAIEnums
from ..LLMinterface import LLMInterface


class OpenAiProvider(LLMInterface):
    """Generate text and embeddings through OpenAI's API."""

    provider_name = "OpenAI"
    user_role = OpenAIEnums.USER.value
    output_tokens_parameter = "max_completion_tokens"
    default_api_url: str | None = None
    resizable_embedding_prefixes: tuple[str, ...] = ("text-embedding-3-",)

    def __init__(
        self,
        api_key: str,
        api_url: str | None = None,
        default_input_max_characters: int = 1000,
        default_output_max_tokens: int = 1000,
        default_generation_temperature: float | None = None,
        embedding_query_prefix: str = "",
        embedding_document_prefix: str = "",
        request_timeout: float = 60.0,
    ):
        self.api_key = api_key
        self.api_url = self.default_api_url if api_url is None else api_url
        self.default_input_max_characters = default_input_max_characters
        self.default_output_max_tokens = default_output_max_tokens
        self.default_generation_temperature = default_generation_temperature
        self.embedding_query_prefix = embedding_query_prefix
        self.embedding_document_prefix = embedding_document_prefix
        self.generation_model: str | None = None
        self.embedding_model: str | None = None
        self.embedding_size: int | None = None
        self.client = OpenAI(
            api_key=self.api_key,
            base_url=self.api_url,
            timeout=request_timeout,
        )
        self.logger = logging.getLogger(type(self).__module__)

    def set_generation_model(self, model_id: str) -> None:
        self.generation_model = model_id

    def set_embedding_model(self, model_id: str, embedding_size: int) -> None:
        self.embedding_model = model_id
        self.embedding_size = embedding_size

    def process_text(self, text: str) -> str:
        """Process the input text to ensure it meets the maximum character limit."""

        return text[:self.default_input_max_characters].strip()

    def generate_text(
        self,
        prompt: str,
        chat_history: list[dict],
        max_output_tokens: int | None = None,
        temperature: float | None = None,
    ) -> str | None:
        """Generate a reply from the prompt and chat history."""

        if not self.client:
            self.logger.error("%s client is not initialized.", self.provider_name)
            return None

        if not self.generation_model:
            self.logger.error("Generation model is not set.")
            return None

        if max_output_tokens is None:
            max_output_tokens = self.default_output_max_tokens
        if temperature is None:
            temperature = self.default_generation_temperature

        user_message = self.construct_prompt(prompt=prompt, role=self.user_role)
        messages = [*chat_history, user_message]

        request_options = {self.output_tokens_parameter: max_output_tokens}
        # Some OpenAI reasoning models reject temperature even when it is set to the default.
        if temperature is not None:
            request_options["temperature"] = temperature

        response = self.client.chat.completions.create(
            model=self.generation_model,
            messages=messages,
            **request_options,
        )
        message = response.choices[0].message if response and response.choices else None
        reply = message.content if message else None
        if not reply:
            self.logger.error("No response data returned from %s.", self.provider_name)
            return None

        # Save the user turn after success so a retry sends it only once.
        chat_history.append(user_message)
        return reply

    def embed_text(self, text: str, document_type: str | None = None) -> list[float] | None:
        """Embed text using the same model for documents and search queries."""
        if not self.client:
            self.logger.error("OpenAI client is not initialized.")
            return None
        if not self.embedding_model:
            self.logger.error("Embedding model is not set.")
            return None

        request_options = {}
        if self.embedding_query_prefix or self.embedding_document_prefix:
            prefix = (
                self.embedding_query_prefix if document_type in ("query", "search_query")
                else self.embedding_document_prefix
            )
            text = prefix + text
            request_options["encoding_format"] = "float"
        supports_custom_size = self.embedding_model.startswith(self.resizable_embedding_prefixes)
        if supports_custom_size and self.embedding_size is not None:
            request_options["dimensions"] = self.embedding_size

        response = self.client.embeddings.create(
            model=self.embedding_model,
            input=text,
            **request_options,
        )
        if not response or not response.data or not response.data[0].embedding:
            self.logger.error("No embedding data returned from %s.", self.provider_name)
            return None
        return self._validate_embedding_size(response.data[0].embedding, self.embedding_size)

    def construct_prompt(self, prompt: str, role: str) -> dict[str, str]:
        return {
            "role": role,
            "content": self.process_text(prompt),
        }
