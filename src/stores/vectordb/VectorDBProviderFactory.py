"""Create the configured vector database provider."""

from controllers.BaseController import BaseController
from helpers.config import Settings

from .providers import QdrantDB
from .VectorDBEnums import VectorDBEnums
from .VectorDBInterface import VectorDBInterface


class VectorDBProviderFactory:
    """Resolve the provider and its local storage path from app settings."""

    def __init__(self, config: Settings):
        self.config = config
        self.base_controller = BaseController(settings=config)

    def create(self, provider: str | None = None) -> VectorDBInterface:
        backend = self.config.VECTOR_DB_BACKEND if provider is None else provider
        if backend.strip().lower() != VectorDBEnums.QDRANT.value:
            raise ValueError(f"Unsupported vector database backend: {backend!r}")

        return QdrantDB(
            db_path=self.base_controller.get_database_path(self.config.VECTOR_DB_PATH),
            distance_method=self.config.VECTOR_DB_DISTANCE_METHOD.strip().lower(),
        )
