import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, SecretStr, model_validator

from .context_policy import (
    CONTEXT_PROFILES,
    DEEPSEEK_V4_CONTEXT_WINDOW,
    DEEPSEEK_V4_MAX_OUTPUT_TOKENS,
    KEEP_RECENT_MESSAGES_MAX,
    KEEP_RECENT_MESSAGES_MIN,
    KEEP_TOOL_CALLS_MAX,
    KEEP_TOOL_CALLS_MIN,
    SUMMARY_TRIGGER_MESSAGES_MAX,
    SUMMARY_TRIGGER_MESSAGES_MIN,
    SUMMARY_TRIGGER_TOKENS_MAX,
    SUMMARY_TRIGGER_TOKENS_MIN,
    TOOL_CLEANUP_TOKENS_MAX,
    TOOL_CLEANUP_TOKENS_MIN,
    canonical_context_policy,
)


class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: SecretStr = Field(min_length=1, max_length=128)


class UserPublic(BaseModel):
    id: uuid.UUID
    username: str
    model: str
    timezone: str
    api_key_configured: bool
    onboarding_completed: bool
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
    context_window: int = Field(default=DEEPSEEK_V4_CONTEXT_WINDOW, ge=8192)
    max_output_tokens: int = Field(default=DEEPSEEK_V4_MAX_OUTPUT_TOKENS, ge=1024)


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


class OnboardingUpdate(BaseModel):
    completed: bool = True


class ContextPolicy(BaseModel):
    mode: Literal["auto", "long_memory", "cost_saver", "custom"] = "auto"
    summary_enabled: bool = True
    summary_trigger_tokens: int = Field(
        default=320_000,
        ge=SUMMARY_TRIGGER_TOKENS_MIN,
        le=SUMMARY_TRIGGER_TOKENS_MAX,
    )
    summary_trigger_messages: int = Field(
        default=160,
        ge=SUMMARY_TRIGGER_MESSAGES_MIN,
        le=SUMMARY_TRIGGER_MESSAGES_MAX,
    )
    keep_recent_messages: int = Field(
        default=48,
        ge=KEEP_RECENT_MESSAGES_MIN,
        le=KEEP_RECENT_MESSAGES_MAX,
    )
    tool_cleanup_tokens: int = Field(
        default=240_000,
        ge=TOOL_CLEANUP_TOKENS_MIN,
        le=TOOL_CLEANUP_TOKENS_MAX,
    )
    keep_tool_calls: int = Field(default=5, ge=KEEP_TOOL_CALLS_MIN, le=KEEP_TOOL_CALLS_MAX)

    @model_validator(mode="after")
    def validate_relationships(self) -> "ContextPolicy":
        if self.mode in CONTEXT_PROFILES:
            canonical = canonical_context_policy({"mode": self.mode})
            for key, value in canonical.items():
                object.__setattr__(self, key, value)
        if self.keep_recent_messages >= self.summary_trigger_messages:
            raise ValueError("keep_recent_messages must be below the message trigger")
        if self.summary_enabled and self.tool_cleanup_tokens >= self.summary_trigger_tokens:
            raise ValueError("tool cleanup must happen before summarization")
        return self


class ConversationContextUpdate(BaseModel):
    use_default: bool = False
    policy: ContextPolicy | None = None

    @model_validator(mode="after")
    def require_policy_or_default(self) -> "ConversationContextUpdate":
        if self.use_default == (self.policy is not None):
            raise ValueError("choose either use_default or a policy")
        return self


class ConversationCreateRequest(BaseModel):
    title: str = Field(default="新对话", min_length=1, max_length=80)
    preset_id: uuid.UUID | None = None


class ConversationSummary(BaseModel):
    id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime
    preset_id: uuid.UUID | None
    preset_name: str
    preset_revision: int
    character_name: str
    greeting: str
    context_policy: ContextPolicy


class ConversationListResponse(BaseModel):
    conversations: list[ConversationSummary]


class ChatStreamRequest(BaseModel):
    conversation_id: uuid.UUID
    message: str = Field(min_length=1, max_length=8000)
    request_id: uuid.UUID


class ChatHistoryMessage(BaseModel):
    id: uuid.UUID
    role: str
    content: str
    sequence: int
    created_at: datetime


class ChatHistoryResponse(BaseModel):
    conversation_id: uuid.UUID
    messages: list[ChatHistoryMessage]
    next_cursor: int | None = None


class PromptPresetInput(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    character_name: str = Field(min_length=1, max_length=40)
    main_prompt: str = Field(min_length=1, max_length=24_000)
    personality: str = Field(default="", max_length=8_000)
    scenario: str = Field(default="", max_length=8_000)
    example_dialogue: str = Field(default="", max_length=12_000)
    greeting: str = Field(default="", max_length=4_000)


class PromptPresetResponse(PromptPresetInput):
    id: uuid.UUID
    revision: int
    is_default: bool
    created_at: datetime
    updated_at: datetime


class PromptPresetListResponse(BaseModel):
    presets: list[PromptPresetResponse]


class PromptPresetExport(BaseModel):
    format: Literal["whale-preset/v1"] = "whale-preset/v1"
    preset: PromptPresetInput


class ApplyPresetRequest(BaseModel):
    preset_id: uuid.UUID
