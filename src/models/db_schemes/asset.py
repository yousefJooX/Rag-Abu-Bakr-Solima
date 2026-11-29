"""Define the fields and indexes for a stored project asset."""

from datetime import datetime

from bson import ObjectId
from pydantic import BaseModel, ConfigDict, Field
from pymongo import ASCENDING, IndexModel


class Asset(BaseModel):
    """Represent a file or other asset owned by a project."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    id: ObjectId | None = Field(None, alias="_id")
    asset_project_id: ObjectId
    asset_type: str = Field(..., min_length=1)
    asset_name: str = Field(..., min_length=1)
    asset_size: int | None = Field(default=None, ge=0)
    asset_config: dict = Field(default_factory=dict)
    asset_created_at: datetime = Field(default_factory=datetime.utcnow)
    asset_updated_at: datetime = Field(default_factory=datetime.utcnow)

    @classmethod
    def get_indexes(cls) -> list[IndexModel]:
        """Describe indexes for finding assets by project or by project and name."""
        return [
            IndexModel(
                [
                    ("asset_project_id", ASCENDING),
                ],
                name="asset_project_id_index_1",
            ),
            IndexModel(
                [
                    ("asset_project_id", ASCENDING),
                    ("asset_name", ASCENDING),
                ],
                name="asset_project_id_name_index_1",
            ),
        ]
