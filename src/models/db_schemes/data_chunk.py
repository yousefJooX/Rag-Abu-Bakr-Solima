"""Define the fields used to represent a stored text chunk."""

from bson.objectid import ObjectId
from pydantic import BaseModel, Field
from pymongo import ASCENDING, IndexModel


class DataChunk(BaseModel):
    """Describe a chunk's text, position, project, and source asset.

    The source asset is optional for chunks saved before asset tracking.
    """

    id: ObjectId | None = Field(None, alias="_id")
    chunk_text: str = Field(..., min_length=1)
    chunk_metadata: dict
    chunk_order: int = Field(..., gt=0)
    chunk_project_id: ObjectId
    chunk_asset_id: ObjectId | None = None

    class Config:
        """Allow MongoDB ObjectId values in this Pydantic schema."""

        arbitrary_types_allowed = True

    @classmethod
    def get_indexes(cls) -> list[IndexModel]:
        """Describe the index for filtering chunks by project and sorting by chunk order."""
        # Keep the index non-unique because each file starts its chunk order at 1.
        return [
            IndexModel(
                [("chunk_project_id", ASCENDING), ("chunk_order", ASCENDING)],
                name="chunk_project_id_chunk_order_index_1",
            )
        ]
