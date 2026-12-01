"""Create the FastAPI app and register its routes."""

from contextlib import ExitStack, asynccontextmanager

from fastapi import FastAPI
from pymongo import AsyncMongoClient

from helpers.config import get_settings
from models.AssetModel import AssetModel
from models.db_schemes import DataChunk, Project
from models.enums.DataBaseEnum import DataBaseEnum
from routes import base, data
from stores.llm.LLMProviderFactory import LLMProviderFactory


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize configured model clients and ensure MongoDB indexes exist."""
    settings = get_settings()
    with ExitStack() as provider_clients:
        factory = LLMProviderFactory(settings, provider_clients)
        # Generation client uses the backend configured for answers.
        app.state.generation_client = factory.create_generation_provider()

        # Embedding client can use a different backend for retrieval vectors.
        app.state.embedding_client = factory.create_embedding_provider()

        mongo_conn = AsyncMongoClient(settings.MONGO_URI)
        try:
            database = mongo_conn[settings.MONGO_DATABASE]
            app.mongo_conn = mongo_conn
            app.db_client = database

            # MongoDB reuses matching indexes and creates missing ones on existing collections.
            projects = database[DataBaseEnum.COLLECTION_PROJECT_NAME.value]
            await projects.create_indexes(Project.get_indexes())

            chunks = database[DataBaseEnum.COLLECTION_CHUNK_NAME.value]
            await chunks.create_indexes(DataChunk.get_indexes())

            await AssetModel.create_instance(database)
            yield
        finally:
            await mongo_conn.close()


app = FastAPI(lifespan=lifespan)
app.include_router(base.base_router)
app.include_router(data.data_router)
