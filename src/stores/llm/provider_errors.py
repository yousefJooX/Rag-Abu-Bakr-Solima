"""Normalize upstream SDK failures without exposing their response bodies."""

from contextlib import contextmanager

import httpx
import httpx2
from anthropic import APIError as AnthropicAPIError
from anthropic import APITimeoutError as AnthropicTimeout
from cohere.core.api_error import ApiError as CohereAPIError
from google.genai.errors import APIError as GeminiAPIError
from huggingface_hub.errors import HfHubHTTPError, InferenceTimeoutError
from openai import APIError as OpenAIAPIError
from openai import APITimeoutError as OpenAITimeout


class ModelProviderError(Exception):
    """Identify which model operation failed and its upstream HTTP status, if any."""

    def __init__(self, operation: str, status: int | None = None, *, timed_out: bool = False):
        super().__init__(operation)
        self.operation = operation
        self.status = status
        self.timed_out = timed_out


@contextmanager
def model_request(operation: str):
    """Translate failures raised by the model call, leaving application errors visible."""
    try:
        yield
    except (
        OpenAITimeout, AnthropicTimeout, InferenceTimeoutError, TimeoutError,
        httpx.TimeoutException, httpx2.TimeoutException,
    ) as error:
        raise ModelProviderError(operation, timed_out=True) from error
    except GeminiAPIError as error:
        raise ModelProviderError(operation, error.code) from error
    except (
        OpenAIAPIError, AnthropicAPIError, CohereAPIError, HfHubHTTPError,
        httpx.HTTPError, httpx2.HTTPError,
    ) as error:
        response = getattr(error, "response", None)
        status = getattr(error, "status_code", None) or getattr(response, "status_code", None)
        raise ModelProviderError(operation, status) from error
