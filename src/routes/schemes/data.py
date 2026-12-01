"""Define the JSON body accepted by the file-processing endpoint."""

from pydantic import BaseModel


class ProcessRequest(BaseModel):
    """Process one saved file or all registered files when file_id is omitted."""

    file_id: str | None = None
    chunk_size: int | None = 100
    overlap_size: int | None = 20
    # Use 1 to clear the project's existing chunks before storing the new chunks.
    do_reset: int | None = 0
