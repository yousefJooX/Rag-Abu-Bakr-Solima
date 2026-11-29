"""Store project assets in MongoDB."""

from typing import Self

from bson import ObjectId

from .BaseDataModel import BaseDataModel
from .db_schemes import Asset
from .enums.DataBaseEnum import DataBaseEnum


class AssetModel(BaseDataModel):
    """Use the Asset schema to save and find documents in MongoDB."""

    def __init__(self, db_client: object):
        super().__init__(db_client=db_client)
        collection_name = DataBaseEnum.COLLECTION_ASSET_NAME.value
        self.collection = self.db_client[collection_name]

    @classmethod
    async def create_instance(cls, db_client: object) -> Self:
        """Initialize the asset indexes before returning the model."""
        asset_model = cls(db_client)
        await asset_model.init_collection()
        return asset_model

    async def init_collection(self) -> None:
        """Ensure the indexes exist on new and existing asset collections."""
        asset_indexes = Asset.get_indexes()
        await self.collection.create_indexes(asset_indexes)

    async def create_asset(self, asset: Asset) -> Asset:
        """Store the asset and its generated defaults, then set its MongoDB ID."""
        asset_document = asset.model_dump(by_alias=True)
        if asset.id is None:
            # PyMongo generates an ObjectId when the document has no _id.
            del asset_document["_id"]

        insert_result = await self.collection.insert_one(asset_document)
        asset.id = insert_result.inserted_id
        return asset

    async def get_all_project_assets(
        self, asset_project_id: str | ObjectId, asset_type: str
    ) -> list[Asset]:
        """Return the assets of the given type that belong to this project."""
        project_object_id = ObjectId(asset_project_id)
        asset_filter = {
            "asset_project_id": project_object_id,
            "asset_type": asset_type,
        }

        cursor = self.collection.find(asset_filter)
        asset_documents = await cursor.to_list()
        return [Asset(**document) for document in asset_documents]

    async def get_asset_record(
        self, asset_project_id: str | ObjectId, asset_name: str
    ) -> Asset | None:
        """Find one asset with the given name in this project."""
        project_object_id = ObjectId(asset_project_id)
        asset_filter = {
            "asset_project_id": project_object_id,
            "asset_name": asset_name,
        }

        asset_document = await self.collection.find_one(asset_filter)
        if asset_document is None:
            return None

        return Asset(**asset_document)
