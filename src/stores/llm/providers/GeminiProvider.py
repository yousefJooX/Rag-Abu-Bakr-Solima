"""Provide chat and text embeddings through the Gemini Developer API."""

import logging

from google import genai
from google.genai import types

from ..LLMEnums import GeminiEnums
from ..LLMinterface import LLMInterface


class GeminiProvider(LLMInterface):
    """Translate mini-RAG prompts and retrieval inputs into Gemini requests."""

    default_generation_model = "gemini-3.1-flash-lite"
    default_embedding_model = "gemini-embedding-2"
    default_embedding_size = 768

    def __init__(
        self,
        api_key: str,
        api_url: str | None = None,
        default_input_max_characters: int = 1000,
        default_output_max_tokens: int = 1000,
        default_generation_temperature: float | None = None,
    ):
        if not api_key:
            raise ValueError("Set GEMINI_API_KEY to use the Gemini provider.")

        self.default_input_max_characters = default_input_max_characters
        self.default_output_max_tokens = default_output_max_tokens
        self.default_generation_temperature = default_generation_temperature
        self.generation_model = self.default_generation_model
        self.embedding_model = self.default_embedding_model
        self.embedding_size = self.default_embedding_size
        self.client = genai.Client(
            api_key=api_key,
            enterprise=False,
            http_options=types.HttpOptions(api_version="v1beta", base_url=api_url),
        )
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
        """Send instructions separately and save the user turn after a text reply."""
        if max_output_tokens is None:
            max_output_tokens = self.default_output_max_tokens
        if temperature is None:
            temperature = self.default_generation_temperature

        user_message = self.construct_prompt(prompt, role=GeminiEnums.USER.value)
        system_instructions = []
        contents = []

        for message in [*chat_history, user_message]:
            role = message["role"]
            text = message["content"]
            if role in (GeminiEnums.SYSTEM.value, GeminiEnums.DEVELOPER.value):
                system_instructions.append(text)
                continue
            if role == GeminiEnums.ASSISTANT.value:
                role = GeminiEnums.MODEL.value
            contents.append(types.Content(role=role, parts=[types.Part(text=text)]))

        response = self.client.models.generate_content(
            model=self.generation_model,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction="\n\n".join(system_instructions) or None,
                max_output_tokens=max_output_tokens,
                temperature=temperature,
            ),
        )
        reply = response.text
        if not reply:
            self.logger.error("Gemini returned no text in the chat response.")
            return None

        chat_history.append(user_message)
        return reply

    def embed_text(self, text: str, document_type: str | None = None) -> list[float] | None:
        """Embed a chunk by default or use the query format for search text."""
        is_query = document_type in ("query", "search_query", GeminiEnums.RETRIEVAL_QUERY.value)
        model_name = self.embedding_model.removeprefix("models/")
        config = types.EmbedContentConfig(output_dimensionality=self.embedding_size)

        # Embedding 2 takes the retrieval instruction in the text itself.
        if model_name == "gemini-embedding-2":
            if is_query:
                text = f"task: search result | query: {text}"
            else:
                text = f"title: none | text: {text}"
        elif model_name == "gemini-embedding-001":
            task = GeminiEnums.RETRIEVAL_QUERY if is_query else GeminiEnums.RETRIEVAL_DOCUMENT
            config.task_type = task.value

        response = self.client.models.embed_content(
            model=self.embedding_model,
            contents=text,
            config=config,
        )
        embedding = response.embeddings[0].values if response.embeddings else None
        if not embedding:
            self.logger.error("Gemini returned no embedding for the supplied text.")
            return None

        return self._validate_embedding_size(embedding, self.embedding_size)

    def construct_prompt(self, prompt: str, role: str) -> dict[str, str]:
        content = prompt[: self.default_input_max_characters].strip()
        return {"role": role, "content": content}
