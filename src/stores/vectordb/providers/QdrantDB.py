"""Store and query mini-RAG vectors in a local Qdrant database."""

import logging
from threading import RLock
from typing import Any
from uuid import UUID, uuid4

from qdrant_client import QdrantClient, models

from ..VectorDBEnums import DistanceMethodEnums
from ..VectorDBInterface import IndexConfigurationError, VectorDBInterface

logger = logging.getLogger(__name__)


class QdrantDB(VectorDBInterface):
    """Manage collections of unnamed dense vectors in Qdrant."""

    def __init__(self, db_path: str, distance_method: str):
        distances = {
            DistanceMethodEnums.EUCLIDEAN.value: models.Distance.EUCLID,
            DistanceMethodEnums.COSINE.value: models.Distance.COSINE,
            DistanceMethodEnums.DOT.value: models.Distance.DOT,
        }
        if distance_method not in distances:
            raise ValueError(f"Unsupported distance method: {distance_method!r}")

        self.db_path = db_path
        self.distance_method = distances[distance_method]
        self.client: QdrantClient | None = None
        self._collection_lock = RLock()

    def connect(self) -> None:
        """Open a local Qdrant client."""
        if self.client is None:
            self.client = QdrantClient(path=self.db_path)

    def disconnect(self) -> None:
        """Close the client and release the local storage lock."""
        if self.client is not None:
            self.client.close()
            self.client = None

    def _require_client(self) -> QdrantClient:
        if self.client is None:
            raise RuntimeError("Call connect() before using QdrantDB.")
        return self.client

    def is_collection_exists(self, collection_name: str) -> bool:
        with self._collection_lock:
            return self._require_client().collection_exists(self._active_name(collection_name))

    def _active_name(self, collection_name: str) -> str:
        """Keep serving legacy collections until a replacement has been published."""
        alias = f"{collection_name}__active"
        return alias if self._require_client().collection_exists(alias) else collection_name

    def list_all_collections(self) -> list[str]:
        response = self._require_client().get_collections()
        return [collection.name for collection in response.collections]

    def get_collection_info(self, collection_name: str) -> dict[str, Any]:
        with self._collection_lock:
            collection = self._require_client().get_collection(self._active_name(collection_name))
            return collection.model_dump(mode="json")

    def delete_collection(self, collection_name: str, *, unpublished_only: bool = False) -> bool:
        with self._collection_lock:
            client = self._require_client()
            active_name = self._active_name(collection_name)
            aliases = client.get_aliases().aliases
            physical_name = next(
                (alias.collection_name for alias in aliases if alias.alias_name == active_name),
                active_name,
            )
            # An interrupted request can reach cleanup after its alias was switched.
            if unpublished_only and any(
                alias.collection_name == physical_name for alias in aliases
            ):
                return False
            return client.delete_collection(physical_name)

    def publish_collection(self, name: str, staging_name: str, *, do_reset: bool) -> None:
        """Switch readers only after a full rebuild, then retire the previous index."""
        with self._collection_lock:
            client = self._require_client()
            alias_name = f"{name}__active"
            previous = next(
                (alias.collection_name for alias in client.get_aliases().aliases
                 if alias.alias_name == alias_name),
                name,
            )
            has_previous = client.collection_exists(previous)
            if has_previous and not do_reset:
                old_vectors = client.get_collection(previous).config.params.vectors
                new_vectors = client.get_collection(staging_name).config.params.vectors
                if old_vectors != new_vectors:
                    raise IndexConfigurationError(
                        "Rebuild with do_reset to change vector configuration."
                    )

            operations = [
                models.DeleteAliasOperation(delete_alias=models.DeleteAlias(alias_name=alias_name)),
                models.CreateAliasOperation(create_alias=models.CreateAlias(
                    alias_name=alias_name, collection_name=staging_name
                )),
            ]
            if not client.update_collection_aliases(operations):
                raise RuntimeError("Could not publish the rebuilt vector index.")
            if has_previous:
                try:
                    client.delete_collection(previous)
                except Exception:
                    logger.warning("Could not remove retired vector collection %s.", previous)

    def create_collection(
        self, collection_name: str, embedding_size: int, do_reset: bool = False
    ) -> bool:
        """Reuse a compatible collection or recreate it when reset is requested."""
        if embedding_size < 1:
            raise ValueError("embedding_size must be at least 1.")

        with self._collection_lock:
            client = self._require_client()
            active_name = self._active_name(collection_name)
            if client.collection_exists(active_name):
                if do_reset:
                    if not self.delete_collection(collection_name):
                        return False
                else:
                    vectors = client.get_collection(active_name).config.params.vectors
                    if vectors == models.VectorParams(
                        size=embedding_size, distance=self.distance_method
                    ):
                        return True
                    raise ValueError(
                        f"Collection {collection_name!r} has an incompatible vector configuration."
                    )

            return client.create_collection(
                collection_name=collection_name,
                vectors_config=models.VectorParams(
                    size=embedding_size, distance=self.distance_method
                ),
            )

    def insert_one(
        self,
        collection_name: str,
        text: str,
        vector: list[float],
        metadata: dict[str, Any] | None = None,
        record_id: str | int | None = None,
    ) -> str | int:
        return self.insert_many(collection_name, [text], [vector], [metadata], [record_id])[0]

    def insert_many(
        self,
        collection_name: str,
        texts: list[str],
        vectors: list[list[float]],
        metadata: list[dict[str, Any] | None] | None = None,
        record_ids: list[str | int | None] | None = None,
        batch_size: int = 50,
    ) -> list[str | int]:
        """Upsert points in batches and return their IDs in input order."""
        client = self._require_client()
        if batch_size < 1:
            raise ValueError("batch_size must be at least 1.")

        count = len(texts)
        row_metadata = [None] * count if metadata is None else metadata
        row_ids = [None] * count if record_ids is None else record_ids
        points = []
        for text, vector, meta, record_id in zip(
            texts, vectors, row_metadata, row_ids, strict=True
        ):
            if record_id is None:
                record_id = str(uuid4())
            elif isinstance(record_id, str):
                record_id = str(UUID(record_id))
            elif type(record_id) is not int or not 0 <= record_id < 2**64:
                raise ValueError("Qdrant point IDs must be UUIDs or unsigned 64-bit integers.")
            points.append(
                models.PointStruct(
                    id=record_id, vector=vector, payload={"text": text, "metadata": meta}
                )
            )

        if not points:
            return []

        with self._collection_lock:
            active_name = self._active_name(collection_name)
            # Validate every vector before the first write, including later batches.
            params = client.get_collection(active_name).config.params.vectors
            if not isinstance(params, models.VectorParams):
                raise ValueError(f"Collection {collection_name!r} needs an unnamed dense vector.")
            if any(len(point.vector) != params.size for point in points):
                raise ValueError(
                    f"Every vector in {collection_name!r} must have {params.size} values."
                )

            for start in range(0, count, batch_size):
                client.upsert(
                    collection_name=active_name,
                    points=points[start : start + batch_size],
                    wait=True,
                )
        return [point.id for point in points]

    def search_by_vector(
        self, collection_name: str, vector: list[float], limit: int = 5
    ) -> list[dict[str, Any]]:
        if limit < 1:
            raise ValueError("limit must be at least 1.")
        with self._collection_lock:
            response = self._require_client().query_points(
                collection_name=self._active_name(collection_name),
                query=vector, limit=limit, with_payload=True,
            )
        results = []
        for point in response.points:
            payload = point.payload or {}
            results.append(
                {
                    "id": point.id,
                    "text": payload.get("text"),
                    "metadata": payload.get("metadata"),
                    "score": point.score,
                }
            )
        return results
