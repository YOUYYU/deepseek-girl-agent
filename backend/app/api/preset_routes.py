import uuid

from fastapi import APIRouter, Response, status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from ..dependencies import CurrentUser, DatabaseSession
from ..errors import APIError
from ..models import PromptPreset
from ..presets import (
    MAX_PRESETS_PER_USER,
    PresetValues,
    apply_values,
    compiled_prompt_for,
    normalize_preset_name,
)
from ..schemas import (
    PromptPresetExport,
    PromptPresetInput,
    PromptPresetListResponse,
    PromptPresetResponse,
)
from ..secret_detection import contains_secret_in

router = APIRouter(prefix="/api/presets", tags=["presets"])


def _response(preset: PromptPreset) -> PromptPresetResponse:
    return PromptPresetResponse(
        id=preset.id,
        name=preset.name,
        character_name=preset.character_name,
        main_prompt=preset.main_prompt,
        personality=preset.personality,
        scenario=preset.scenario,
        example_dialogue=preset.example_dialogue,
        greeting=preset.greeting,
        revision=preset.revision,
        is_default=preset.is_default,
        created_at=preset.created_at,
        updated_at=preset.updated_at,
    )


def _values(payload: PromptPresetInput) -> PresetValues:
    return PresetValues(**payload.model_dump())


def _guard_payload(payload: PromptPresetInput) -> None:
    if contains_secret_in([str(value) for value in payload.model_dump().values()]):
        raise APIError(422, "SECRET_DETECTED", "Remove secrets before saving this preset.")


async def _owned_preset(
    session: DatabaseSession, user_id: uuid.UUID, preset_id: uuid.UUID
) -> PromptPreset:
    preset = await session.scalar(
        select(PromptPreset).where(PromptPreset.id == preset_id, PromptPreset.user_id == user_id)
    )
    if preset is None:
        raise APIError(404, "PRESET_NOT_FOUND", "That preset does not exist.")
    return preset


async def _create(
    payload: PromptPresetInput,
    user: CurrentUser,
    session: DatabaseSession,
) -> PromptPreset:
    _guard_payload(payload)
    count = await session.scalar(
        select(func.count()).select_from(PromptPreset).where(PromptPreset.user_id == user.id)
    )
    if count is not None and count >= MAX_PRESETS_PER_USER:
        raise APIError(422, "PRESET_LIMIT_REACHED", "Delete a preset before creating another.")
    display_name, normalized_name = normalize_preset_name(payload.name)
    if not display_name:
        raise APIError(422, "INVALID_PRESET", "Preset name cannot be empty.")
    preset = PromptPreset(
        user_id=user.id,
        name=display_name,
        normalized_name=normalized_name,
        character_name=payload.character_name.strip(),
        main_prompt=payload.main_prompt.strip(),
        personality=payload.personality.strip(),
        scenario=payload.scenario.strip(),
        example_dialogue=payload.example_dialogue.strip(),
        greeting=payload.greeting.strip(),
        is_default=False,
    )
    try:
        compiled_prompt_for(user, preset)
    except ValueError as exc:
        raise APIError(422, "PROMPT_TOO_LONG", "The compiled prompt is too long.") from exc
    session.add(preset)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise APIError(409, "PRESET_NAME_TAKEN", "Use a different preset name.") from exc
    await session.refresh(preset)
    return preset


@router.get("", response_model=PromptPresetListResponse)
async def list_presets(user: CurrentUser, session: DatabaseSession) -> PromptPresetListResponse:
    presets = (
        await session.scalars(
            select(PromptPreset)
            .where(PromptPreset.user_id == user.id)
            .order_by(PromptPreset.is_default.desc(), PromptPreset.updated_at.desc())
        )
    ).all()
    return PromptPresetListResponse(presets=[_response(preset) for preset in presets])


@router.post("", response_model=PromptPresetResponse, status_code=status.HTTP_201_CREATED)
async def create_preset(
    payload: PromptPresetInput, user: CurrentUser, session: DatabaseSession
) -> PromptPresetResponse:
    return _response(await _create(payload, user, session))


@router.post("/import", response_model=PromptPresetResponse, status_code=status.HTTP_201_CREATED)
async def import_preset(
    payload: PromptPresetExport, user: CurrentUser, session: DatabaseSession
) -> PromptPresetResponse:
    if len(payload.model_dump_json().encode("utf-8")) > 65_536:
        raise APIError(422, "PRESET_IMPORT_TOO_LARGE", "The preset file is too large.")
    base_name = " ".join(payload.preset.name.split())
    candidate = base_name
    suffix = 2
    while await session.scalar(
        select(PromptPreset.id).where(
            PromptPreset.user_id == user.id,
            PromptPreset.normalized_name == candidate.casefold(),
        )
    ):
        candidate = f"{base_name} 副本 {suffix}"
        suffix += 1
    imported = payload.preset.model_copy(update={"name": candidate[:80]})
    return _response(await _create(imported, user, session))


@router.get("/{preset_id}", response_model=PromptPresetResponse)
async def get_preset(
    preset_id: uuid.UUID, user: CurrentUser, session: DatabaseSession
) -> PromptPresetResponse:
    return _response(await _owned_preset(session, user.id, preset_id))


@router.put("/{preset_id}", response_model=PromptPresetResponse)
async def update_preset(
    preset_id: uuid.UUID,
    payload: PromptPresetInput,
    user: CurrentUser,
    session: DatabaseSession,
) -> PromptPresetResponse:
    _guard_payload(payload)
    preset = await _owned_preset(session, user.id, preset_id)
    apply_values(preset, _values(payload))
    preset.revision += 1
    try:
        compiled_prompt_for(user, preset)
        await session.commit()
    except ValueError as exc:
        await session.rollback()
        raise APIError(422, "PROMPT_TOO_LONG", "The compiled prompt is too long.") from exc
    except IntegrityError as exc:
        await session.rollback()
        raise APIError(409, "PRESET_NAME_TAKEN", "Use a different preset name.") from exc
    await session.refresh(preset)
    return _response(preset)


@router.post("/{preset_id}/duplicate", response_model=PromptPresetResponse, status_code=201)
async def duplicate_preset(
    preset_id: uuid.UUID, user: CurrentUser, session: DatabaseSession
) -> PromptPresetResponse:
    source = await _owned_preset(session, user.id, preset_id)
    base = f"{source.name} 副本"
    candidate = base
    suffix = 2
    while await session.scalar(
        select(PromptPreset.id).where(
            PromptPreset.user_id == user.id,
            PromptPreset.normalized_name == candidate.casefold(),
        )
    ):
        candidate = f"{base} {suffix}"
        suffix += 1
    payload = PromptPresetInput(
        name=candidate[:80],
        character_name=source.character_name,
        main_prompt=source.main_prompt,
        personality=source.personality,
        scenario=source.scenario,
        example_dialogue=source.example_dialogue,
        greeting=source.greeting,
    )
    return _response(await _create(payload, user, session))


@router.put("/{preset_id}/default", response_model=PromptPresetResponse)
async def set_default_preset(
    preset_id: uuid.UUID, user: CurrentUser, session: DatabaseSession
) -> PromptPresetResponse:
    preset = await _owned_preset(session, user.id, preset_id)
    await session.execute(
        update(PromptPreset).where(PromptPreset.user_id == user.id).values(is_default=False)
    )
    preset.is_default = True
    await session.commit()
    await session.refresh(preset)
    return _response(preset)


@router.get("/{preset_id}/export", response_model=PromptPresetExport)
async def export_preset(
    preset_id: uuid.UUID, user: CurrentUser, session: DatabaseSession, response: Response
) -> PromptPresetExport:
    preset = await _owned_preset(session, user.id, preset_id)
    response.headers["Content-Disposition"] = (
        f'attachment; filename="whale-preset-{preset.id}.json"'
    )
    return PromptPresetExport(
        preset=PromptPresetInput(
            name=preset.name,
            character_name=preset.character_name,
            main_prompt=preset.main_prompt,
            personality=preset.personality,
            scenario=preset.scenario,
            example_dialogue=preset.example_dialogue,
            greeting=preset.greeting,
        )
    )


@router.delete("/{preset_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_preset(preset_id: uuid.UUID, user: CurrentUser, session: DatabaseSession) -> None:
    preset = await _owned_preset(session, user.id, preset_id)
    count = await session.scalar(
        select(func.count()).select_from(PromptPreset).where(PromptPreset.user_id == user.id)
    )
    if count is None or count <= 1:
        raise APIError(422, "LAST_PRESET_REQUIRED", "Keep at least one preset.")
    if preset.is_default:
        raise APIError(422, "DEFAULT_PRESET_REQUIRED", "Choose another default preset first.")
    await session.delete(preset)
    await session.commit()
