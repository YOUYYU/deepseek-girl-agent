from __future__ import annotations

from copy import deepcopy
from typing import Any, Literal, TypedDict

ContextMode = Literal["auto", "long_memory", "cost_saver", "custom"]

# DeepSeek V4 Flash and Pro both expose a 1M-token context window. These
# application limits intentionally leave headroom for prompts, tools, and the
# app-level response cap while still making the larger V4 window useful.
DEEPSEEK_V4_CONTEXT_WINDOW = 1_000_000
DEEPSEEK_V4_MAX_OUTPUT_TOKENS = 384_000
APP_MAX_OUTPUT_TOKENS = 32_768

SUMMARY_TRIGGER_TOKENS_MIN = 32_000
SUMMARY_TRIGGER_TOKENS_MAX = 850_000
SUMMARY_TRIGGER_MESSAGES_MIN = 40
SUMMARY_TRIGGER_MESSAGES_MAX = 500
KEEP_RECENT_MESSAGES_MIN = 12
KEEP_RECENT_MESSAGES_MAX = 160
TOOL_CLEANUP_TOKENS_MIN = 16_000
TOOL_CLEANUP_TOKENS_MAX = 700_000
KEEP_TOOL_CALLS_MIN = 1
KEEP_TOOL_CALLS_MAX = 10
MAX_EMERGENCY_CONTEXT_TOKENS = 900_000
EMERGENCY_CONTEXT_RATIO = 0.8


def emergency_context_limit(context_window: int) -> int:
    return min(MAX_EMERGENCY_CONTEXT_TOKENS, int(context_window * EMERGENCY_CONTEXT_RATIO))


class ContextPolicyData(TypedDict):
    mode: ContextMode
    summary_enabled: bool
    summary_trigger_tokens: int
    summary_trigger_messages: int
    keep_recent_messages: int
    tool_cleanup_tokens: int
    keep_tool_calls: int


CONTEXT_PROFILES: dict[str, ContextPolicyData] = {
    "auto": {
        "mode": "auto",
        "summary_enabled": True,
        "summary_trigger_tokens": 320_000,
        "summary_trigger_messages": 160,
        "keep_recent_messages": 48,
        "tool_cleanup_tokens": 240_000,
        "keep_tool_calls": 5,
    },
    "long_memory": {
        "mode": "long_memory",
        "summary_enabled": True,
        "summary_trigger_tokens": 720_000,
        "summary_trigger_messages": 320,
        "keep_recent_messages": 96,
        "tool_cleanup_tokens": 512_000,
        "keep_tool_calls": 8,
    },
    "cost_saver": {
        "mode": "cost_saver",
        "summary_enabled": True,
        "summary_trigger_tokens": 128_000,
        "summary_trigger_messages": 80,
        "keep_recent_messages": 24,
        "tool_cleanup_tokens": 96_000,
        "keep_tool_calls": 3,
    },
}


def default_context_policy() -> ContextPolicyData:
    return deepcopy(CONTEXT_PROFILES["auto"])


def canonical_context_policy(values: dict[str, Any]) -> ContextPolicyData:
    mode = values.get("mode", "auto")
    if mode in CONTEXT_PROFILES:
        return deepcopy(CONTEXT_PROFILES[mode])
    return {
        "mode": "custom",
        "summary_enabled": bool(values["summary_enabled"]),
        "summary_trigger_tokens": int(values["summary_trigger_tokens"]),
        "summary_trigger_messages": int(values["summary_trigger_messages"]),
        "keep_recent_messages": int(values["keep_recent_messages"]),
        "tool_cleanup_tokens": int(values["tool_cleanup_tokens"]),
        "keep_tool_calls": int(values["keep_tool_calls"]),
    }
