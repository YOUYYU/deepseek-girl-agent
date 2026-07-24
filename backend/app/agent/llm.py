from langchain_openai import ChatOpenAI
from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    PermissionDeniedError,
    RateLimitError,
)
from pydantic import SecretStr

from ..catalog import get_model_catalog, validate_model
from ..config import get_settings
from ..errors import APIError
from ..key_crypto import decrypt_api_key
from ..models import User


def get_llm_for_user(user: User) -> ChatOpenAI:
    if user.encrypted_api_key is None:
        raise APIError(422, "API_KEY_REQUIRED", "Add a DeepSeek API key before chatting.")

    model = validate_model(user.deepseek_model)
    catalog_models = {entry.id for entry in get_model_catalog()}
    if model not in catalog_models:
        raise APIError(422, "MODEL_NOT_ALLOWED", "Select a model from the server catalog.")

    settings = get_settings()
    api_key = decrypt_api_key(user.encrypted_api_key)
    return ChatOpenAI(
        model=model,
        api_key=SecretStr(api_key),
        base_url=settings.deepseek_base_url.rstrip("/"),
        timeout=settings.upstream_timeout_seconds,
        max_retries=1,
        streaming=True,
    )


def translate_model_error(exc: Exception) -> APIError:
    if isinstance(exc, (AuthenticationError, PermissionDeniedError)):
        return APIError(422, "DEEPSEEK_KEY_REJECTED", "DeepSeek rejected this API key.")
    if isinstance(exc, RateLimitError):
        return APIError(429, "DEEPSEEK_RATE_LIMITED", "DeepSeek rate-limited this API key.")
    if isinstance(exc, (APIConnectionError, APITimeoutError)):
        return APIError(
            503,
            "DEEPSEEK_UNAVAILABLE",
            "DeepSeek could not be reached. Try again later.",
        )
    if isinstance(exc, APIStatusError):
        status_code = getattr(exc, "status_code", None)
        if status_code == 402:
            return APIError(
                402,
                "DEEPSEEK_BALANCE_REQUIRED",
                "The DeepSeek account needs available balance.",
            )
        if isinstance(exc, BadRequestError) or status_code in {400, 404, 409, 422}:
            return APIError(422, "DEEPSEEK_REQUEST_REJECTED", "DeepSeek rejected the request.")
        if isinstance(status_code, int) and status_code >= 500:
            return APIError(
                503,
                "DEEPSEEK_UNAVAILABLE",
                "DeepSeek could not be reached. Try again later.",
            )
    return APIError(502, "DEEPSEEK_REQUEST_FAILED", "The model request failed.")
