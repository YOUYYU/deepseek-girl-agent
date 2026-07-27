from __future__ import annotations

import uuid
from dataclasses import dataclass

from .agent.prompt import (
    DEFAULT_CHARACTER_NAME,
    DEFAULT_EXAMPLE_DIALOGUE,
    DEFAULT_GREETING,
    DEFAULT_MAIN_PROMPT,
    DEFAULT_PERSONALITY,
    DEFAULT_PRESET_NAME,
    DEFAULT_SCENARIO,
    compile_system_prompt,
)
from .context_policy import ContextPolicyData, default_context_policy
from .models import Conversation, PromptPreset, User

MAX_COMPILED_PROMPT_LENGTH = 32_000
MAX_PRESETS_PER_USER = 30


def normalize_preset_name(name: str) -> tuple[str, str]:
    display = " ".join(name.split()).strip()
    return display, display.casefold()


def compiled_prompt_for(user: User, preset: PromptPreset) -> str:
    compiled = compile_system_prompt(
        username=user.username,
        character_name=preset.character_name,
        main_prompt=preset.main_prompt,
        personality=preset.personality,
        scenario=preset.scenario,
        example_dialogue=preset.example_dialogue,
    )
    if len(compiled) > MAX_COMPILED_PROMPT_LENGTH:
        raise ValueError("compiled prompt is too long")
    return compiled


def create_default_preset(user: User) -> PromptPreset:
    return PromptPreset(
        id=uuid.uuid4(),
        user_id=user.id,
        name=DEFAULT_PRESET_NAME,
        normalized_name=DEFAULT_PRESET_NAME.casefold(),
        character_name=DEFAULT_CHARACTER_NAME,
        main_prompt=DEFAULT_MAIN_PROMPT,
        personality=DEFAULT_PERSONALITY,
        scenario=DEFAULT_SCENARIO,
        example_dialogue=DEFAULT_EXAMPLE_DIALOGUE,
        greeting=DEFAULT_GREETING,
        revision=1,
        is_default=True,
    )


def conversation_from_preset(
    user: User,
    preset: PromptPreset,
    *,
    title: str = "新对话",
    context_policy: ContextPolicyData | dict[str, object] | None = None,
) -> Conversation:
    return Conversation(
        user_id=user.id,
        title=title,
        preset_id=preset.id,
        preset_name=preset.name,
        preset_revision=preset.revision,
        character_name=preset.character_name,
        system_prompt=compiled_prompt_for(user, preset),
        greeting=preset.greeting,
        context_policy=dict(context_policy or user.context_policy or default_context_policy()),
    )


@dataclass(frozen=True, slots=True)
class PresetValues:
    name: str
    character_name: str
    main_prompt: str
    personality: str
    scenario: str
    example_dialogue: str
    greeting: str


def apply_values(preset: PromptPreset, values: PresetValues) -> None:
    name, normalized = normalize_preset_name(values.name)
    preset.name = name
    preset.normalized_name = normalized
    preset.character_name = values.character_name.strip()
    preset.main_prompt = values.main_prompt.strip()
    preset.personality = values.personality.strip()
    preset.scenario = values.scenario.strip()
    preset.example_dialogue = values.example_dialogue.strip()
    preset.greeting = values.greeting.strip()
