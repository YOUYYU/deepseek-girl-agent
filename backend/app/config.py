from functools import lru_cache
from typing import Annotated

from cryptography.fernet import Fernet
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = Field(
        default="postgresql+asyncpg://whale:whale@localhost:5432/whale",
        validation_alias="DATABASE_URL",
    )
    redis_url: str = Field(default="redis://localhost:6379/0", validation_alias="REDIS_URL")
    secret_key: str = Field(validation_alias="SECRET_KEY")
    fernet_key: str = Field(validation_alias="FERNET_KEY")
    fernet_previous_keys: Annotated[list[str], NoDecode] = Field(
        default=[], validation_alias="FERNET_PREVIOUS_KEYS"
    )
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default=["http://localhost:5173"], validation_alias="CORS_ORIGINS"
    )
    cookie_secure: bool = Field(default=False, validation_alias="COOKIE_SECURE")
    cookie_domain: str | None = Field(default=None, validation_alias="COOKIE_DOMAIN")
    allowed_deepseek_models: Annotated[list[str], NoDecode] = Field(
        default=[
            "deepseek-v4-flash",
            "deepseek-v4-pro",
        ],
        validation_alias="ALLOWED_DEEPSEEK_MODELS",
    )
    model_catalog_path: str = Field(
        default="backend/config/models.json",
        validation_alias="MODEL_CATALOG_PATH",
    )
    max_users: int = Field(default=1000, validation_alias="MAX_USERS")
    max_conversations_per_user: int = Field(
        default=50, validation_alias="MAX_CONVERSATIONS_PER_USER"
    )
    max_concurrent_chats: int = Field(default=10, validation_alias="MAX_CONCURRENT_CHATS")
    daily_messages_per_user: int = Field(default=100, validation_alias="DAILY_MESSAGES_PER_USER")
    access_token_minutes: int = Field(default=15, validation_alias="ACCESS_TOKEN_MINUTES")
    refresh_token_days: int = Field(default=7, validation_alias="REFRESH_TOKEN_DAYS")
    jwt_issuer: str = Field(default="whale-girl-agent", validation_alias="JWT_ISSUER")
    jwt_audience: str = Field(default="whale-girl-web", validation_alias="JWT_AUDIENCE")
    refresh_cookie_name: str = Field(
        default="whale_refresh", validation_alias="REFRESH_COOKIE_NAME"
    )
    chat_lock_ttl_seconds: int = Field(default=120, validation_alias="CHAT_LOCK_TTL_SECONDS")
    auth_rate_window_seconds: int = Field(default=300, validation_alias="AUTH_RATE_WINDOW_SECONDS")
    register_rate_limit: int = Field(default=10, validation_alias="REGISTER_RATE_LIMIT")
    login_rate_limit: int = Field(default=20, validation_alias="LOGIN_RATE_LIMIT")
    refresh_rate_limit: int = Field(default=120, validation_alias="REFRESH_RATE_LIMIT")
    deepseek_base_url: str = Field(
        default="https://api.deepseek.com", validation_alias="DEEPSEEK_BASE_URL"
    )
    upstream_timeout_seconds: float = Field(
        default=20.0, validation_alias="UPSTREAM_TIMEOUT_SECONDS"
    )
    searxng_url: str = Field(default="http://localhost:8080", validation_alias="SEARXNG_URL")
    tool_timeout_seconds: float = Field(default=10.0, validation_alias="TOOL_TIMEOUT_SECONDS")

    @field_validator(
        "cors_origins", "allowed_deepseek_models", "fernet_previous_keys", mode="before"
    )
    @classmethod
    def split_csv(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("secret_key")
    @classmethod
    def validate_secret_key(cls, value: str) -> str:
        if len(value) < 32:
            raise ValueError("SECRET_KEY must contain at least 32 characters")
        return value

    @field_validator("fernet_key")
    @classmethod
    def validate_fernet_key(cls, value: str) -> str:
        try:
            Fernet(value.encode("ascii"))
        except (ValueError, UnicodeEncodeError) as exc:
            raise ValueError("FERNET_KEY must be a valid Fernet key") from exc
        return value

    @field_validator("fernet_previous_keys")
    @classmethod
    def validate_previous_fernet_keys(cls, value: list[str]) -> list[str]:
        for key in value:
            try:
                Fernet(key.encode("ascii"))
            except (ValueError, UnicodeEncodeError) as exc:
                raise ValueError("FERNET_PREVIOUS_KEYS contains an invalid key") from exc
        return value

    @field_validator("allowed_deepseek_models")
    @classmethod
    def validate_models(cls, value: list[str]) -> list[str]:
        if not value:
            raise ValueError("ALLOWED_DEEPSEEK_MODELS must not be empty")
        return value

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, value: list[str]) -> list[str]:
        if not value or "*" in value:
            raise ValueError("CORS_ORIGINS must be an explicit non-empty allowlist")
        return value

    @field_validator(
        "max_users",
        "max_conversations_per_user",
        "max_concurrent_chats",
        "daily_messages_per_user",
        "access_token_minutes",
        "refresh_token_days",
        "chat_lock_ttl_seconds",
        "auth_rate_window_seconds",
        "register_rate_limit",
        "login_rate_limit",
        "refresh_rate_limit",
    )
    @classmethod
    def validate_positive_limits(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("limits must be positive")
        return value

    @field_validator("upstream_timeout_seconds", "tool_timeout_seconds")
    @classmethod
    def validate_positive_timeout(cls, value: float) -> float:
        if value <= 0:
            raise ValueError("timeouts must be positive")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
