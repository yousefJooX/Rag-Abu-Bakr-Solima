"""Define the request and response bodies for the NLP routes."""

from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints


class PushRequest(BaseModel):
    """Choose whether to rebuild the project's vector collection during indexing."""

    do_reset: bool = False


class SearchRequest(BaseModel):
    """Supply the query text and maximum number of chunks to retrieve."""

    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    limit: int = Field(default=5, ge=1)


class AnswerRequest(SearchRequest):
    """Accept a question and an optional prompt locale such as en, ar, or fr."""

    language: str | None = None


class AnswerSource(BaseModel):
    """Identify a vector record and the excerpt included in the answer prompt."""

    id: int | str
    text: str


class AnswerResponse(BaseModel):
    """Return a generated answer and the excerpts passed to the model."""

    answer: str | None
    sources: list[AnswerSource]
