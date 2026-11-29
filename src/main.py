"""Create the FastAPI app and register its routes."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from pymongo import AsyncMongoClient

from helpers.config import get_settings
from models.AssetModel import AssetModel
from models.db_schemes import DataChunk, Project
from models.enums.DataBaseEnum import DataBaseEnum
from routes import base, data


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Make MongoDB available while the app runs and close the client on shutdown.

    Store the client and selected database on the app and ensure the indexes
    for projects, chunks, and assets exist before serving requests.
    """
    settings = get_settings()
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
