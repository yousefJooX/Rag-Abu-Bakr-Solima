"""Provide text generation through Anthropic's Messages API."""

import logging

from anthropic import Anthropic

from ..LLMEnums import AnthropicEnums
from ..LLMinterface import LLMInterface


class AnthropicProvider(LLMInterface):
    """Generate replies with Claude's Messages API."""

    def __init__(
        self,
        api_key: str,
        api_url: str | None = None,
        default_input_max_characters: int = 1000,
        default_output_max_tokens: int = 1000,
        default_generation_temperature: float | None = None,
    ):
        self.default_input_max_characters = default_input_max_characters
        self.default_output_max_tokens = default_output_max_tokens
        self.default_generation_temperature = default_generation_temperature
        self.generation_model: str | None = None
        self.client = Anthropic(api_key=api_key, base_url=api_url)
        self.logger = logging.getLogger(__name__)

    def set_generation_model(self, model_id: str) -> None:
        self.generation_model = model_id

    def set_embedding_model(self, model_id: str, embedding_size: int) -> None:
        raise NotImplementedError("Anthropic does not provide an embeddings API.")

    def generate_text(
        self,
        prompt: str,
        chat_history: list[dict],
        max_output_tokens: int | None = None,
        temperature: float | None = None,
    ) -> str | None:
        if not self.generation_model:
            self.logger.error("Anthropic generation model is not set.")
            return None

        if max_output_tokens is None:
            max_output_tokens = self.default_output_max_tokens
        if temperature is not None or self.default_generation_temperature is not None:
            self.logger.warning("Anthropic uses the model's default sampling settings.")

        user_message = self.construct_prompt(prompt, role=AnthropicEnums.USER.value)

        # Claude receives system instructions separately from conversation messages.
        system_messages = []
        messages = []
        for message in chat_history:
            if message["role"] == AnthropicEnums.SYSTEM.value:
                system_messages.append(message["content"])
            else:
                messages.append(message)
        messages.append(user_message)

        system_options = {}
        if system_messages:
            system_options["system"] = "\n\n".join(system_messages)

        response = self.client.messages.create(
            model=self.generation_model,
            messages=messages,
            max_tokens=max_output_tokens,
            **system_options,
        )

        reply = "".join(
            block.text for block in response.content if block.type == AnthropicEnums.TEXT.value
        )
        if not reply:
            self.logger.error("Anthropic returned no text in the message response.")
            return None

        chat_history.append(user_message)
        return reply

    def embed_text(self, text: str, document_type: str | None = None) -> list[float] | None:
        raise NotImplementedError("Anthropic does not provide an embeddings API.")

    def construct_prompt(self, prompt: str, role: str) -> dict[str, str]:
        content = prompt[:self.default_input_max_characters].strip()
        return {"role": role, "content": content}
