"""Expose indexing, semantic search, and question answering for projects."""

import logging
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request, status
from starlette.concurrency import run_in_threadpool

from controllers.NLPController import NLPController
from models import ResponseSignal
from models.ChunkModel import ChunkModel
from models.db_schemes import Project
from models.ProjectModel import ProjectModel
from stores.llm.provider_errors import ModelProviderError
from stores.vectordb.VectorDBInterface import IndexConfigurationError

from .schemes.nlp import AnswerRequest, AnswerResponse, PushRequest, SearchRequest

nlp_router = APIRouter(prefix="/api/v1/nlp", tags=["api_v1", "nlp"])
logger = logging.getLogger("uvicorn.error")


def _model_http_error(error: ModelProviderError, project_id: str) -> HTTPException:
    """Report upstream failures without logging prompts or provider response bodies."""
    if error.status == 429:
        code = status.HTTP_429_TOO_MANY_REQUESTS
        signal = ResponseSignal.MODEL_RATE_LIMITED.value
        message = "The model provider is rate-limiting requests."
    elif error.timed_out or error.status in {408, 504}:
        code = status.HTTP_504_GATEWAY_TIMEOUT
        signal = "model_timeout"
        message = "The model provider timed out."
    elif error.status == 503:
        code = status.HTTP_503_SERVICE_UNAVAILABLE
        signal = "model_unavailable"
        message = "The model provider is temporarily unavailable."
    else:
        code = status.HTTP_502_BAD_GATEWAY
        signal = "model_request_failed"
        message = "The model provider could not complete the request."

    logger.warning(
        "Model %s failed for project %r (upstream status %s, response status %d).",
        error.operation, project_id, error.status, code,
    )
    return HTTPException(code, detail={
        "signal": signal,
        "operation": error.operation,
        "message": message,
    })


async def _get_project(request: Request, project_id: str) -> Project:
    """Look up a project by its URL identifier or return a 404 response."""
    project = await ProjectModel(request.app.db_client).get_project_by_id(project_id)
    if project is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            detail={
                "signal": ResponseSignal.PROJECT_NOT_FOUND.value,
                "message": (
                    "Project not found. Upload a file to "
                    "/api/v1/data/upload/{project_id} to create it."
                ),
            },
        )
    return project


def _controller(request: Request) -> NLPController:
    """Build a controller from the shared clients initialized at startup."""
    return NLPController(
        vectordb_client=request.app.state.vector_db_client,
        embedding_client=request.app.state.embedding_client,
        generation_client=request.app.state.generation_client,
        default_language=request.app.state.default_language,
    )


def _require_embedding_client(controller: NLPController) -> None:
    """Return a 503 response when the app has no embedding backend."""
    if controller.embedding_client is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "signal": ResponseSignal.EMBEDDING_BACKEND_NOT_CONFIGURED.value,
                "message": (
                    "Set EMBEDDING_BACKEND, EMBEDDING_MODEL_ID, and EMBEDDING_MODEL_SIZE, "
                    "then restart the app."
                ),
            },
        )


async def _require_index(controller: NLPController, project: Project) -> None:
    """Return a 404 response when the project has no vector collection."""
    collection_name = controller.create_collection_name(project.project_id)
    if not await run_in_threadpool(
        controller.vectordb_client.is_collection_exists, collection_name
    ):
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            detail={
                "signal": ResponseSignal.PROJECT_INDEX_NOT_FOUND.value,
                "message": (
                    "Project index not found. Process the files and call "
                    "POST /api/v1/nlp/index/push/{project_id} to generate embeddings."
                ),
            },
        )


@nlp_router.post("/index/push/{project_id}")
async def index_project(request: Request, project_id: str, push_request: PushRequest):
    """Read project chunks from MongoDB in pages and index them in the vector database."""
    project = await _get_project(request, project_id)
    controller = _controller(request)
    _require_embedding_client(controller)
    chunk_model = ChunkModel(request.app.db_client)
    inserted_items_count = 0
    page_no = 1
    collection_name = controller.create_collection_name(project.project_id)
    staging_name = f"{collection_name}__{uuid4().hex}"
    published = False
    try:
        while chunks := await chunk_model.get_project_chunks(project.id, page_no):
            chunks_ids = list(range(inserted_items_count, inserted_items_count + len(chunks)))
            inserted_items_count += await run_in_threadpool(
                controller.index_into_vector_db, project, chunks, chunks_ids,
                collection_name=staging_name,
            )
            page_no += 1

        if not inserted_items_count:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, ResponseSignal.INSERT_INTO_VECTORDB_ERROR.value
            )
        await run_in_threadpool(
            controller.vectordb_client.publish_collection,
            collection_name, staging_name, do_reset=push_request.do_reset,
        )
        published = True
    except ModelProviderError as error:
        raise _model_http_error(error, project.project_id) from None
    except IndexConfigurationError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None
    finally:
        if not published:
            try:
                await run_in_threadpool(
                    controller.vectordb_client.delete_collection,
                    staging_name,
                    unpublished_only=True,
                )
            except Exception:
                logger.warning("Could not remove unfinished vector collection %s.", staging_name)
    return {
        "signal": ResponseSignal.INSERT_INTO_VECTORDB_SUCCESS.value,
        "inserted_items_count": inserted_items_count,
    }


@nlp_router.get("/index/info/{project_id}")
async def get_project_index_info(request: Request, project_id: str):
    """Return the project's vector collection settings and statistics."""
    project = await _get_project(request, project_id)
    controller = _controller(request)
    await _require_index(controller, project)
    return {
        "signal": ResponseSignal.VECTORDB_COLLECTION_RETRIEVED.value,
        "collection_info": await run_in_threadpool(
            controller.get_vector_db_collection_info, project
        ),
    }


@nlp_router.post("/index/search/{project_id}")
async def search_index(request: Request, project_id: str, search_request: SearchRequest):
    """Return the project chunks most similar to the search text."""
    project = await _get_project(request, project_id)
    controller = _controller(request)
    await _require_index(controller, project)
    _require_embedding_client(controller)
    try:
        results = await run_in_threadpool(
            controller.search_vector_db_collection,
            project, search_request.text, search_request.limit,
        )
    except ModelProviderError as error:
        raise _model_http_error(error, project.project_id) from None
    return {"signal": ResponseSignal.VECTORDB_SEARCH_SUCCESS.value, "results": results}


@nlp_router.post("/index/answer/{project_id}", response_model=AnswerResponse)
async def answer_rag(request: Request, project_id: str, answer_request: AnswerRequest):
    """Answer a question using the project's indexed chunks and return the sources."""
    project = await _get_project(request, project_id)
    controller = _controller(request)
    await _require_index(controller, project)
    _require_embedding_client(controller)
    if controller.generation_client is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Configure a generation backend.")

    try:
        answer, sources = await run_in_threadpool(
            controller.answer_rag_question,
            project,
            answer_request.text,
            answer_request.limit,
            language=answer_request.language,
        )
    except ModelProviderError as error:
        raise _model_http_error(error, project.project_id) from None
    if sources and (answer is None or not answer.strip()):
        raise _model_http_error(ModelProviderError("generation"), project.project_id)
    return {"answer": answer, "sources": sources}
