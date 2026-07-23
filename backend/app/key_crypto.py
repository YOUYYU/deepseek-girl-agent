from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from .config import get_settings
from .errors import APIError


def _cipher() -> MultiFernet:
    settings = get_settings()
    keys = [settings.fernet_key, *settings.fernet_previous_keys]
    return MultiFernet([Fernet(key.encode("ascii")) for key in keys])


def encrypt_api_key(api_key: str) -> bytes:
    normalized = api_key.strip()
    if len(normalized) < 16 or len(normalized) > 512:
        raise APIError(422, "INVALID_API_KEY", "The API key format is invalid.")
    return _cipher().encrypt(normalized.encode("utf-8"))


def decrypt_api_key(encrypted_api_key: bytes) -> str:
    try:
        return _cipher().decrypt(encrypted_api_key).decode("utf-8")
    except (InvalidToken, UnicodeDecodeError) as exc:
        raise APIError(
            500, "API_KEY_DECRYPTION_FAILED", "The stored API key is unavailable."
        ) from exc


def rotate_api_key_encryption(encrypted_api_key: bytes) -> bytes:
    try:
        return _cipher().rotate(encrypted_api_key)
    except InvalidToken as exc:
        raise APIError(
            500, "API_KEY_ROTATION_FAILED", "A stored API key could not be rotated."
        ) from exc
