"""Load the configuration required to run Mini RAG."""

from pydantic import PositiveInt, field_validator
from pydantic_settings import BaseSettings

from stores.llm.LLMEnums import LLMEnums


class Settings(BaseSettings):
    """Define the app's identity, provider credentials, upload limits, and database settings."""

    APP_NAME: str
    APP_VERSION: str
    AUTHOR: str
    MONGO_URI: str
    MONGO_DATABASE: str
    # ========================= LLM Config =========================
    OPENAI_API_KEY: str | None = None
    OPENROUTER_API_KEY: str | None = None
    NVIDIA_API_KEY: str | None = None
    COHERE_API_KEY: str | None = None
    ANTHROPIC_API_KEY: str | None = None
    GEMINI_API_KEY: str | None = None
    HF_TOKEN: str | None = None
    SOVEREIGNEG_API_KEY: str | None = None
    FILE_ALLOWED_TYPES: list[str]
    FILE_MAX_SIZE_MB: int
    FILE_DEFAULT_CHUNK_SIZE: int

    GENERATION_BACKEND: LLMEnums | None = None
    GENERATION_MODEL_ID: str | None = None
    EMBEDDING_BACKEND: LLMEnums | None = None
    EMBEDDING_MODEL_ID: str | None = None
    EMBEDDING_MODEL_SIZE: PositiveInt | None = None
    DEFAULT_INPUT_MAX_CHARACTERS: PositiveInt | None = None
    DEFAULT_OUTPUT_MAX_TOKENS: PositiveInt | None = None
    DEFAULT_GENERATION_TEMPERATURE: float | None = None
    OPENAI_API_URL: str | None = None
    OPENAI_COMPATIBLE_TIMEOUT_SECONDS: PositiveInt = 60
    OPENAI_EMBEDDING_QUERY_PREFIX: str = ""
    OPENAI_EMBEDDING_DOCUMENT_PREFIX: str = ""
    OLLAMA_API_URL: str | None = None
    HF_GENERATION_URL: str | None = None
    HF_EMBEDDING_URL: str | None = None
    HF_QUERY_PROMPT_NAME: str | None = None
    HF_DOCUMENT_PROMPT_NAME: str | None = None

    # ========================= Vector DB Config =========================
    VECTOR_DB_BACKEND: str = "qdrant"
    VECTOR_DB_PATH: str = "qdrant_db"
    VECTOR_DB_DISTANCE_METHOD: str = "cosine"
    # ========================== Template Config ==================================
    DEFAULT_LANGUAGE: str = "en"

    @field_validator("GENERATION_BACKEND", "EMBEDDING_BACKEND", mode="before")
    @classmethod
    def normalize_backend(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower() or None
        return value

    class Config:
        """Read UTF-8 .env values and match environment variable names by case."""

        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


def get_settings() -> Settings:
    """Load settings and validate the required values from the environment and .env."""
    return Settings()
