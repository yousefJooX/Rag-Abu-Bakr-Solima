"""Provide shared settings and file storage helpers for controllers."""

import os
import random
import string

from helpers.config import Settings, get_settings


class BaseController:
    """Give controllers a common location for uploaded files."""

    def __init__(self, settings: Settings | None = None):
        """Load settings and resolve the storage path relative to the source folder."""
        self.app_settings = get_settings() if settings is None else settings
        self.base_dir = os.path.dirname(os.path.dirname(__file__))
        self.files_dir = os.path.join(self.base_dir, "assets", "files")

        self.database_dir = os.path.join(self.base_dir, "assets", "databases")

    def generate_random_string(self, length: int = 12) -> str:
        """Generate a prefix of letters and digits for a stored filename."""
        letters = string.ascii_letters + string.digits
        return "".join(random.choice(letters) for i in range(length))

    def get_database_path(self, db_name: str) -> str:
        """Return the local storage directory for the named database."""
        database_path = os.path.join(self.database_dir, db_name)
        os.makedirs(database_path, exist_ok=True)
        return database_path
