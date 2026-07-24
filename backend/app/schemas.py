import uuid
from datetime import datetime

from pydantic import BaseModel, Field, SecretStr


class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: SecretStr = Field(min_length=1, max_length=128)


class UserPublic(BaseModel):
    id: uuid.UUID
    username: str
    model: str
    timezone: str
    api_key_configured: bool
    created_at: datetime


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserPublic


class ModelCatalogEntry(BaseModel):
    id: str
    label: str
    description: str
    context_window: int = Field(default=65536, ge=8192)


class SettingsResponse(BaseModel):
    api_key_configured: bool
    model: str
    models: list[ModelCatalogEntry]


class SettingsUpdate(BaseModel):
    model: str
    api_key: SecretStr | None = None


class SettingsTestResponse(BaseModel):
    status: str
    model: str
    billing_notice: str


class DeleteAccountRequest(BaseModel):
    password: SecretStr = Field(min_length=1, max_length=128)


class ChatStreamRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    request_id: uuid.UUID


class ChatHistoryMessage(BaseModel):
    id: uuid.UUID
    role: str
    content: str
    sequence: int
    created_at: datetime


class ChatHistoryResponse(BaseModel):
    messages: list[ChatHistoryMessage]
    next_cursor: int | None = None
