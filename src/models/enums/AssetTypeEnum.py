"""Define the asset types stored in MongoDB."""

from enum import StrEnum


class AssetTypeEnum(StrEnum):
    """Enumerate the types of assets that can be stored in the database."""

    FILE = "file"
    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"
    DOCUMENT = "document"
    OTHER = "other"
