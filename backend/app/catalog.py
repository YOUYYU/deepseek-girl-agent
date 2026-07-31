import json
import logging
from pathlib import Path

from .config import get_settings
from .errors import APIError
from .schemas import ModelCatalogEntry

logger = logging.getLogger(__name__)


def _catalog_path() -> Path:
    configured = Path(get_settings().model_catalog_path)
    if configured.exists():
        return configured
    if configured.parts and configured.parts[0] == "backend":
        candidate = Path(*configured.parts[1:])
        if candidate.exists():
            return candidate
    return configured


def get_model_catalog() -> list[ModelCatalogEntry]:
    settings = get_settings()
    entries: dict[str, ModelCatalogEntry] = {}
    try:
        payload = json.loads(_catalog_path().read_text(encoding="utf-8"))
        for item in payload.get("models", []):
            entry = ModelCatalogEntry.model_validate(item)
            entries[entry.id] = entry
    except (OSError, ValueError, TypeError):
        logger.warning(
            "Model catalog could not be loaded; falling back to server defaults.",
            exc_info=True,
        )
        entries = {}

    return [
        entries.get(
            model_id,
            ModelCatalogEntry(
                id=model_id,
                label=model_id,
                description="Server-approved DeepSeek model",
            ),
        )
        for model_id in settings.allowed_deepseek_models
    ]


def validate_model(model: str) -> str:
    normalized = model.strip()
    if normalized not in get_settings().allowed_deepseek_models:
        raise APIError(422, "MODEL_NOT_ALLOWED", "Select a model from the server catalog.")
    return normalized


def default_model() -> str:
    return get_settings().allowed_deepseek_models[0]
