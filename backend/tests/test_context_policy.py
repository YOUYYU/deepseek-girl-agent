import pytest
from pydantic import ValidationError

from app.catalog import get_model_catalog
from app.context_policy import (
    APP_MAX_OUTPUT_TOKENS,
    CONTEXT_PROFILES,
    DEEPSEEK_V4_CONTEXT_WINDOW,
    DEEPSEEK_V4_MAX_OUTPUT_TOKENS,
    emergency_context_limit,
)
from app.schemas import ContextPolicy

pytestmark = pytest.mark.no_state_cleanup


def test_v4_catalog_and_application_output_limits_match_official_model_spec() -> None:
    catalog = {entry.id: entry for entry in get_model_catalog()}

    assert set(catalog) == {"deepseek-v4-flash", "deepseek-v4-pro"}
    assert all(entry.context_window == DEEPSEEK_V4_CONTEXT_WINDOW for entry in catalog.values())
    assert all(
        entry.max_output_tokens == DEEPSEEK_V4_MAX_OUTPUT_TOKENS for entry in catalog.values()
    )
    assert APP_MAX_OUTPUT_TOKENS == 32_768


@pytest.mark.parametrize(
    ("mode", "tokens", "messages", "kept", "cleanup", "tool_calls"),
    [
        ("cost_saver", 128_000, 80, 24, 96_000, 3),
        ("auto", 320_000, 160, 48, 240_000, 5),
        ("long_memory", 720_000, 320, 96, 512_000, 8),
    ],
)
def test_v4_context_profiles_are_canonical(
    mode: str,
    tokens: int,
    messages: int,
    kept: int,
    cleanup: int,
    tool_calls: int,
) -> None:
    policy = ContextPolicy(mode=mode)  # type: ignore[arg-type]

    assert policy.model_dump() == CONTEXT_PROFILES[mode]
    assert policy.summary_trigger_tokens == tokens
    assert policy.summary_trigger_messages == messages
    assert policy.keep_recent_messages == kept
    assert policy.tool_cleanup_tokens == cleanup
    assert policy.keep_tool_calls == tool_calls


def test_custom_context_policy_accepts_documented_extremes() -> None:
    minimum = ContextPolicy(
        mode="custom",
        summary_enabled=True,
        summary_trigger_tokens=32_000,
        summary_trigger_messages=40,
        keep_recent_messages=12,
        tool_cleanup_tokens=16_000,
        keep_tool_calls=1,
    )
    maximum = ContextPolicy(
        mode="custom",
        summary_enabled=True,
        summary_trigger_tokens=850_000,
        summary_trigger_messages=500,
        keep_recent_messages=160,
        tool_cleanup_tokens=700_000,
        keep_tool_calls=10,
    )

    assert minimum.summary_trigger_tokens == 32_000
    assert maximum.summary_trigger_tokens == 850_000


@pytest.mark.parametrize(
    "changes",
    [
        {"keep_recent_messages": 160, "summary_trigger_messages": 160},
        {"tool_cleanup_tokens": 320_000, "summary_trigger_tokens": 320_000},
        {"summary_trigger_tokens": 850_001},
        {"tool_cleanup_tokens": 700_001},
    ],
)
def test_custom_context_policy_rejects_unsafe_values(changes: dict[str, int]) -> None:
    values = {
        "mode": "custom",
        "summary_enabled": True,
        "summary_trigger_tokens": 320_000,
        "summary_trigger_messages": 160,
        "keep_recent_messages": 48,
        "tool_cleanup_tokens": 240_000,
        "keep_tool_calls": 5,
    }

    with pytest.raises(ValidationError):
        ContextPolicy.model_validate(values | changes)


def test_emergency_guard_uses_eighty_percent_of_v4_context() -> None:
    assert emergency_context_limit(DEEPSEEK_V4_CONTEXT_WINDOW) == 800_000
    assert emergency_context_limit(2_000_000) == 900_000
