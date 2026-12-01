"""Configure an OpenAI client for the LLM provider interface."""

import logging

from openai import OpenAI

from ..LLMinterface import LLMInterface

from ..LLMEnums import OpenAIEnums


class OpenAiProvider(LLMInterface):
    def __init__(
        self,
        api_key: str,
        api_url: str | None = None,
        default_input_max_characters: int = 1000,
        default_output_max_tokens: int = 1000,
        default_generation_temperature: float = 0.1,
    ):
        self.api_key = api_key
        self.api_url = api_url
        self.default_input_max_characters = default_input_max_characters
        self.default_output_max_tokens = default_output_max_tokens
        self.default_generation_temperature = default_generation_temperature
        self.generation_model = None
        self.embedding_model = None
        self.client = OpenAI(
            api_key=self.api_key,
            base_url=self.api_url,
        )
        self.logger = logging.getLogger(__name__)

    def set_generation_model(self, model_id: str):
        self.generation_model = model_id

    def set_embedding_model(self, model_id: str , embedding_size: int):
        self.embedding_model = model_id
        self.embedding_size = embedding_size


    def process_text(self, text: str) -> str:
        """Process the input text to ensure it meets the maximum character limit."""

        return text[:self.default_input_max_characters].strip()

    def generate_text(self, prompt: str,
                      chat_history: list[dict],
                       max_output_tokens: int = None,
                       temperature: float = None) -> str:
        """Generate a reply from the prompt and chat history."""

        if  not  self.client:
            self.logger.error("OpenAI client is not initialized.")
            return None

        if not self.generation_model:
            self.logger.error("Generation model is not set.")
            return None

        max_output_tokens = max_output_tokens if max_output_tokens is not None else self.default_output_max_tokens
        temperature = temperature if temperature is not None else self.default_generation_temperature


        chat_history.append(
            self.construct_prompt(prompt=prompt, role=OpenAIEnums.USER.value)
        )

        response = self.client.chat.completions.create(
            model=self.generation_model,
            messages=chat_history,
            max_tokens=max_output_tokens,
            temperature=temperature
        )
        # Log missing completion data before returning None to the caller.
        if not response or not response.choices or len(response.choices) == 0 or not response.choices[0].message:
            self.logger.error("No response data returned from OpenAI.")
            return None
        return response.choices[0].message.content


    def embed_text(self, text: str, document_type: str = None) -> list[float]:
        # Implementation for generating embeddings with OpenAI
        if  not  self.client:
            self.logger.error("OpenAI client is not initialized.")
            return None
        if not self.embedding_model:
            self.logger.error("Embedding model is not set.")
            return None
        response = self.client.embeddings.create(
            model=self.embedding_model,
            input=text,
        )
        if not response or not response.data or len(response.data) == 0 or not response.data[0].embedding:
            self.logger.error("No embedding data returned from OpenAI.")
            return None
        return response.data[0].embedding


    def construct_prompt(self, prompt: str, role: str) -> str:
        # Implementation for constructing prompts with OpenAI
        return {
            "role": role,
            "content": self.process_text(prompt)
        }
