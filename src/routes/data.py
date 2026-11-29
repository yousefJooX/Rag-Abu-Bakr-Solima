"""Expose endpoints to upload and process a project's files."""

import logging
from typing import Annotated

import aiofiles
from aiofiles.os import remove as remove_file
from fastapi import APIRouter, Depends, Request, UploadFile, status
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from pymongo.errors import ConnectionFailure, WriteConcernError

from controllers import DataController, ProcessController
from helpers.config import Settings, get_settings
from models import ResponseSignal
from models.AssetModel import AssetModel
from models.ChunkModel import ChunkModel
from models.db_schemes import Asset, DataChunk, Project
from models.enums.AssetTypeEnum import AssetTypeEnum
from models.ProjectModel import ProjectModel

from .schemes.data import ProcessRequest

logger = logging.getLogger('uvicorn.error')
data_router = APIRouter(
    prefix="/api/v1/data",
    tags=["api_v1", "data"],
)


@data_router.post("/upload/{project_id}")
async def upload_data(
    request: Request,
    project_id: str,
    file: UploadFile,
    app_settings: Annotated[Settings, Depends(get_settings)],
):
    """Save the uploaded file, register its asset, and return both IDs."""
    data_controller = DataController()

    is_valid, result_signal = data_controller.validate_uploaded_file(file=file)
    if not is_valid:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"signal": result_signal}
        )

    database = request.app.db_client
    project_model = ProjectModel(db_client=database)
    try:
        project = await project_model.get_project_or_create_one(project_id=project_id)
    except ValidationError:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"signal": ResponseSignal.PROJECT_ID_INVALID.value},
        )

    file_created = False
    try:
        file_path, file_id = data_controller.generate_unique_filepath(
            orig_file_name=file.filename,
            project_id=project.project_id,
        )
        # Copy the upload in blocks so memory use stays bounded while writing.
        async with aiofiles.open(file_path, "xb") as output_file:
            file_created = True
            while chunk := await file.read(app_settings.FILE_DEFAULT_CHUNK_SIZE):
                await output_file.write(chunk)

        asset = Asset(
            asset_project_id=project.id,
            asset_type=AssetTypeEnum.FILE.value,
            asset_name=file_id,
            asset_size=file.size,
            asset_config={"file_path": file_path},
        )
        asset_model = AssetModel(db_client=database)
        asset_record = await asset_model.create_asset(asset)
    except Exception as error:
        logger.exception("Could not save upload for project %s", project_id)

        # A connection or acknowledgment error can leave a saved asset pointing to this file.
        write_outcome_unknown = isinstance(error, (ConnectionFailure, WriteConcernError))
        if file_created and not write_outcome_unknown:
            try:
                await remove_file(file_path)
            except OSError:
                logger.exception("Could not remove the failed upload")

        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"signal": ResponseSignal.FILE_UPLOAD_FAILED.value},
        )

    return JSONResponse(
        content={
            "signal": ResponseSignal.FILE_UPLOADED_SUCCESSFULLY.value,
            "file_id": file_id,
            "asset_id": str(asset_record.id),
            "project_id": project.project_id,
        },
    )


@data_router.post("/process/{project_id}")
async def process_endpoint(request: Request, project_id: str, payload: ProcessRequest):
    """Split a saved file, store its chunks, and return the chunks and insert count."""
    try:
        Project(project_id=project_id)
    except ValidationError:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"signal": ResponseSignal.PROJECT_ID_INVALID.value},
        )

    file_id = payload.file_id
    do_reset = payload.do_reset
    process_controller = ProcessController(project_id=project_id)
    file_content = process_controller.get_file_content(file_id=file_id)
    if not file_content:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"signal": ResponseSignal.FILE_PROCESSING_FAILED.value}
        )
    chunks = process_controller.process_file_content(
        file_content=file_content,
        file_id=file_id,
        chunk_size=payload.chunk_size,
        overlap_size=payload.overlap_size,
    )
    if not chunks:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"signal": ResponseSignal.FILE_PROCESSING_FAILED.value}
        )

    project_model = ProjectModel(db_client=request.app.db_client)
    project = await project_model.get_project_or_create_one(project_id=project_id)
    file_chunks_records = [
        DataChunk(
            chunk_text=chunk.page_content,
            chunk_metadata=chunk.metadata,
            chunk_order=order,
            chunk_project_id=project.id,
        )
        for order, chunk in enumerate(chunks, start=1)
    ]
    chunk_model = ChunkModel(db_client=request.app.db_client)

    # Validate and split the file first so a failed split leaves existing chunks in place.
    if do_reset == 1:
        _ = await chunk_model.delete_chunk_by_project_id(project_id=project.id)

    inserted_chunks = await chunk_model.insert_chunks_bulk(chunks=file_chunks_records)

    return JSONResponse(
        content={
            "signal": ResponseSignal.FILE_PROCESSED_SUCCESSFULLY.value,
            "file_id": file_id,
            "num_chunks": len(chunks),
            "chunks": [chunk.model_dump() for chunk in chunks],
            "inserted_chunks": inserted_chunks,
            "processed_files": 1,
        }
    )
