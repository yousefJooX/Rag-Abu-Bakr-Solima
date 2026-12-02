"""Store and query mini-RAG vectors in a local Qdrant database."""

from typing import Any
from uuid import UUID, uuid4

from qdrant_client import QdrantClient, models

from ..VectorDBEnums import DistanceMethodEnums
from ..VectorDBInterface import VectorDBInterface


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
        return self._require_client().collection_exists(collection_name=collection_name)

    def list_all_collections(self) -> list[str]:
        response = self._require_client().get_collections()
        return [collection.name for collection in response.collections]

    def get_collection_info(self, collection_name: str) -> dict[str, Any]:
        collection = self._require_client().get_collection(collection_name=collection_name)
        return collection.model_dump(mode="json")

    def delete_collection(self, collection_name: str) -> bool:
        if not self.is_collection_exists(collection_name):
            return False
        return self._require_client().delete_collection(collection_name=collection_name)

    def create_collection(
        self, collection_name: str, embedding_size: int, do_reset: bool = False
    ) -> bool:
        """Reuse a compatible collection or recreate it when reset is requested."""
        if embedding_size < 1:
            raise ValueError("embedding_size must be at least 1.")

        client = self._require_client()
        if self.is_collection_exists(collection_name):
            if do_reset:
                if not client.delete_collection(collection_name=collection_name):
                    return False
            else:
                collection = client.get_collection(collection_name=collection_name)
                vectors = collection.config.params.vectors
                if (
                    isinstance(vectors, models.VectorParams)
                    and vectors.size == embedding_size
                    and vectors.distance == self.distance_method
                ):
                    return True
                raise ValueError(
                    f"Collection {collection_name!r} has an incompatible vector configuration."
                )

        return client.create_collection(
            collection_name=collection_name,
            vectors_config=models.VectorParams(size=embedding_size, distance=self.distance_method),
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

        # Validate every vector before the first write, including vectors in later batches.
        collection = client.get_collection(collection_name=collection_name)
        params = collection.config.params.vectors
        if not isinstance(params, models.VectorParams):
            raise ValueError(f"Collection {collection_name!r} needs an unnamed dense vector.")
        if any(len(point.vector) != params.size for point in points):
            raise ValueError(f"Every vector in {collection_name!r} must have {params.size} values.")

        for start in range(0, count, batch_size):
            client.upsert(
                collection_name=collection_name,
                points=points[start : start + batch_size],
                wait=True,
            )
        return [point.id for point in points]

    def search_by_vector(
        self, collection_name: str, vector: list[float], limit: int = 5
    ) -> list[dict[str, Any]]:
        if limit < 1:
            raise ValueError("limit must be at least 1.")
        response = self._require_client().query_points(
            collection_name=collection_name, query=vector, limit=limit, with_payload=True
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
