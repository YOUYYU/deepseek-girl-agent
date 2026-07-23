from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = Field(
        default="postgresql+asyncpg://whale:whale@localhost:5432/whale",
        validation_alias="DATABASE_URL",
    )
    redis_url: str = Field(default="redis://localhost:6379/0", validation_alias="REDIS_URL")
    secret_key: str = Field(
        default="local-development-secret-change-me-32-chars",
        validation_alias="SECRET_KEY",
    )
    fernet_key: str = Field(default="", validation_alias="FERNET_KEY")
    cors_origins: list[str] = Field(
        default=["http://localhost:5173"], validation_alias="CORS_ORIGINS"
    )
    cookie_secure: bool = Field(default=False, validation_alias="COOKIE_SECURE")
    cookie_domain: str | None = Field(default=None, validation_alias="COOKIE_DOMAIN")
    allowed_deepseek_models: list[str] = Field(
        default=["deepseek-chat", "deepseek-reasoner"],
        validation_alias="ALLOWED_DEEPSEEK_MODELS",
    )
    model_catalog_path: str = Field(
        default="backend/config/models.json",
        validation_alias="MODEL_CATALOG_PATH",
    )
    max_users: int = Field(default=1000, validation_alias="MAX_USERS")
    max_concurrent_chats: int = Field(default=10, validation_alias="MAX_CONCURRENT_CHATS")
    daily_messages_per_user: int = Field(default=100, validation_alias="DAILY_MESSAGES_PER_USER")

    @field_validator("cors_origins", "allowed_deepseek_models", mode="before")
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

    @field_validator("max_users", "max_concurrent_chats", "daily_messages_per_user")
    @classmethod
    def validate_positive_limits(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("limits must be positive")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
