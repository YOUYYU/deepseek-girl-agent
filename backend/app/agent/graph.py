import re
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any, Literal

from langchain.agents import create_agent
from langchain.agents.middleware import (
    AgentMiddleware,
    ClearToolUsesEdit,
    ContextEditingMiddleware,
    ModelCallLimitMiddleware,
    ModelRequest,
    ModelResponse,
    SummarizationMiddleware,
    ToolCallLimitMiddleware,
)
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.messages.utils import count_tokens_approximately
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from sqlalchemy import func, select

from ..catalog import get_model_catalog
from ..context_policy import (
    ContextPolicyData,
    default_context_policy,
    emergency_context_limit,
)
from ..database import session_factory
from ..models import (
    ChatMessage,
    Conversation,
    ConversationState,
    MessageRole,
    MessageStatus,
    User,
)
from .llm import get_llm_for_user, translate_model_error_chain
from .tools import AGENT_TOOLS

CONTEXT_BATCH_SIZE = 200
MAX_CONTEXT_MESSAGES = 1000
MAX_SUMMARY_LENGTH = 12000
SUMMARY_PREFIX = "Here is a summary of the conversation to date:\n\n"
_SECRET_PATTERNS = (
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~-]+"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{8,}\b"),
    re.compile(r"(?i)(api[_ -]?key\s*[:=]\s*)\S+"),
)


@dataclass(frozen=True, slots=True)
class AgentStreamEvent:
    kind: Literal["token", "summary", "context_notice"]
    content: str = ""
    summary_through_sequence: int | None = None
    trimmed_messages: int = 0


@dataclass(slots=True)
class ContextLoad:
    messages: list[BaseMessage]
    trimmed_messages: int
    previous_summary: str
    summary_through_sequence: int


@dataclass(slots=True)
class ContextTrimTracker:
    trimmed_messages: int = 0


def _trim_complete_turns(messages: list[BaseMessage], max_tokens: int) -> list[BaseMessage]:
    if count_tokens_approximately(messages) <= max_tokens:
        return messages

    turns: list[list[BaseMessage]] = []
    current: list[BaseMessage] = []
    for message in messages:
        if isinstance(message, HumanMessage) and current:
            turns.append(current)
            current = []
        current.append(message)
    if current:
        turns.append(current)

    selected: list[list[BaseMessage]] = []
    tokens = 0
    for turn in reversed(turns):
        turn_tokens = count_tokens_approximately(turn)
        if selected and tokens + turn_tokens > max_tokens:
            break
        selected.append(turn)
        tokens += turn_tokens
    selected.reverse()
    return [message for turn in selected for message in turn]


class ContextGuardMiddleware(AgentMiddleware):
    def __init__(self, max_tokens: int, tracker: ContextTrimTracker) -> None:
        self.max_tokens = max_tokens
        self.tracker = tracker

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Any,
    ) -> ModelResponse:
        trimmed = _trim_complete_turns(request.messages, self.max_tokens)
        self.tracker.trimmed_messages = max(
            self.tracker.trimmed_messages,
            len(request.messages) - len(trimmed),
        )
        return await handler(request.override(messages=trimmed))


def _content_text(content: object) -> str:
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""

    chunks: list[str] = []
    for block in content:
        if isinstance(block, str):
            chunks.append(block)
        elif isinstance(block, dict):
            text = block.get("text") or block.get("content")
            if isinstance(text, str):
                chunks.append(text)
    return "".join(chunks)


def _redact_summary(value: str) -> str:
    redacted = value[:MAX_SUMMARY_LENGTH]
    for pattern in _SECRET_PATTERNS:
        redacted = pattern.sub(
            lambda match: f"{match.group(1)}[REDACTED]" if match.lastindex else "[REDACTED]",
            redacted,
        )
    return redacted.strip()


def _catalog_context_window(model_id: str) -> int:
    for entry in get_model_catalog():
        if entry.id == model_id:
            return entry.context_window
    return 65536


async def _conversation_context(
    user: User,
    conversation_id: uuid.UUID,
    current_message: str,
    max_tokens: int,
) -> ContextLoad:
    async with session_factory() as session:
        state = await session.get(ConversationState, conversation_id)
        summary_through = state.summary_through_sequence if state is not None else 0
        filters = [
            ChatMessage.user_id == user.id,
            ChatMessage.conversation_id == conversation_id,
            ChatMessage.status == MessageStatus.COMPLETED,
            ChatMessage.sequence > summary_through,
            ChatMessage.role.in_([MessageRole.USER, MessageRole.ASSISTANT]),
        ]
        total_available = (
            await session.scalar(select(func.count()).select_from(ChatMessage).where(*filters)) or 0
        )
        stored: list[ChatMessage] = []
        before_sequence: int | None = None
        token_total = count_tokens_approximately([HumanMessage(content=current_message)])
        exhausted_budget = False
        while len(stored) < MAX_CONTEXT_MESSAGES:
            page_filters = list(filters)
            if before_sequence is not None:
                page_filters.append(ChatMessage.sequence < before_sequence)
            page = list(
                await session.scalars(
                    select(ChatMessage)
                    .where(*page_filters)
                    .order_by(ChatMessage.sequence.desc())
                    .limit(min(CONTEXT_BATCH_SIZE, MAX_CONTEXT_MESSAGES - len(stored)))
                )
            )
            if not page:
                break
            for item in page:
                message = (
                    HumanMessage(content=item.content)
                    if item.role == MessageRole.USER
                    else AIMessage(content=item.content)
                )
                message.additional_kwargs["lc_sequence"] = item.sequence
                item_tokens = count_tokens_approximately([message])
                if stored and token_total + item_tokens > max_tokens:
                    exhausted_budget = True
                    break
                stored.append(item)
                token_total += item_tokens
            if exhausted_budget or len(page) < CONTEXT_BATCH_SIZE:
                break
            before_sequence = page[-1].sequence

    previous_summary = state.summary if state is not None else ""
    messages: list[BaseMessage] = []
    if previous_summary:
        messages.append(
            HumanMessage(
                content=f"{SUMMARY_PREFIX}{previous_summary}",
                additional_kwargs={"lc_source": "summarization"},
            )
        )
    for item in reversed(stored):
        message: BaseMessage
        if item.role == MessageRole.USER:
            message = HumanMessage(content=item.content)
        else:
            message = AIMessage(content=item.content)
        message.additional_kwargs["lc_sequence"] = item.sequence
        messages.append(message)
    messages.append(HumanMessage(content=current_message))
    return ContextLoad(
        messages=messages,
        trimmed_messages=max(0, total_available - len(stored)),
        previous_summary=previous_summary,
        summary_through_sequence=summary_through,
    )


def _summary_from_state(
    messages: list[BaseMessage],
    *,
    previous_summary: str,
    previous_boundary: int,
) -> tuple[str, int] | None:
    for message in messages:
        if message.additional_kwargs.get("lc_source") != "summarization":
            continue
        content = _content_text(message.content)
        if content.startswith(SUMMARY_PREFIX):
            content = content[len(SUMMARY_PREFIX) :]
        summary = _redact_summary(content)
        if not summary or summary == previous_summary:
            continue
        retained_sequences = [
            sequence
            for candidate in messages
            if candidate.additional_kwargs.get("lc_source") != "summarization"
            and isinstance((sequence := candidate.additional_kwargs.get("lc_sequence")), int)
        ]
        boundary = min(retained_sequences) - 1 if retained_sequences else previous_boundary
        if boundary > previous_boundary:
            return summary, boundary
    return None


def _metadata_request_id(metadata: object) -> str | None:
    if not isinstance(metadata, dict):
        return None
    request_id = metadata.get("request_id")
    return request_id if isinstance(request_id, str) else None


async def stream_agent_events(
    user: User,
    conversation_id: uuid.UUID,
    request_id: uuid.UUID,
    current_message: str,
    checkpointer: AsyncPostgresSaver,
    *,
    retry: bool = False,
) -> AsyncIterator[AgentStreamEvent]:
    llm = get_llm_for_user(user)
    context_window = _catalog_context_window(user.deepseek_model)
    emergency_limit = emergency_context_limit(context_window)
    async with session_factory() as session:
        conversation = await session.scalar(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.user_id == user.id,
            )
        )
        if conversation is None:
            raise RuntimeError("conversation disappeared before the agent run")
        policy: ContextPolicyData = dict(conversation.context_policy or default_context_policy())  # type: ignore[assignment]
        system_prompt = conversation.system_prompt
    tracker = ContextTrimTracker()
    middleware: list[AgentMiddleware] = [
        ContextEditingMiddleware(
            edits=[
                ClearToolUsesEdit(
                    trigger=policy["tool_cleanup_tokens"],
                    keep=policy["keep_tool_calls"],
                )
            ]
        ),
        ContextGuardMiddleware(emergency_limit, tracker),
        ModelCallLimitMiddleware(run_limit=8, exit_behavior="error"),
        ToolCallLimitMiddleware(run_limit=15, exit_behavior="error"),
    ]
    if policy["summary_enabled"]:
        middleware.insert(
            2,
            SummarizationMiddleware(
                model=llm,
                trigger=[
                    ("tokens", policy["summary_trigger_tokens"]),
                    ("messages", policy["summary_trigger_messages"]),
                ],
                keep=("messages", policy["keep_recent_messages"]),
                trim_tokens_to_summarize=min(12000, policy["summary_trigger_tokens"] // 2),
            ),
        )
    graph = create_agent(
        model=llm,
        tools=AGENT_TOOLS,
        system_prompt=system_prompt,
        middleware=middleware,
        checkpointer=checkpointer,
        name="ds_chan_agent",
    )
    config = {
        "configurable": {
            "thread_id": str(conversation_id),
        },
        "metadata": {"request_id": str(request_id)},
    }
    snapshot = await graph.aget_state(config)
    checkpoint_messages = snapshot.values.get("messages", [])
    if not isinstance(checkpoint_messages, list):
        checkpoint_messages = []
    checkpoint_request_id = _metadata_request_id(snapshot.metadata)
    context = ContextLoad([], 0, "", 0)

    if retry and checkpoint_request_id == str(request_id) and checkpoint_messages:
        final_message = checkpoint_messages[-1]
        if isinstance(final_message, AIMessage) and not final_message.tool_calls:
            recovered = _content_text(final_message.content)
            if recovered:
                yield AgentStreamEvent("token", recovered)
                async with session_factory() as session:
                    state = await session.get(ConversationState, conversation_id)
                previous_summary = state.summary if state is not None else ""
                previous_boundary = state.summary_through_sequence if state is not None else 0
                summary = _summary_from_state(
                    checkpoint_messages,
                    previous_summary=previous_summary,
                    previous_boundary=previous_boundary,
                )
                if summary:
                    yield AgentStreamEvent(
                        "summary", summary[0], summary_through_sequence=summary[1]
                    )
                return

    if not checkpoint_messages:
        context = await _conversation_context(
            user,
            conversation_id,
            current_message,
            emergency_limit,
        )
        messages = context.messages
        if context.trimmed_messages:
            yield AgentStreamEvent("context_notice", trimmed_messages=context.trimmed_messages)
    elif retry and checkpoint_request_id == str(request_id):
        messages = []
    else:
        async with session_factory() as session:
            current_sequence = await session.scalar(
                select(ChatMessage.sequence).where(
                    ChatMessage.user_id == user.id,
                    ChatMessage.conversation_id == conversation_id,
                    ChatMessage.request_id == request_id,
                    ChatMessage.role == MessageRole.USER,
                )
            )
            state = await session.get(ConversationState, conversation_id)
        context.previous_summary = state.summary if state is not None else ""
        context.summary_through_sequence = (
            state.summary_through_sequence if state is not None else 0
        )
        messages = [
            HumanMessage(
                content=current_message,
                additional_kwargs={"lc_sequence": current_sequence},
            )
        ]
    buffered_tokens: list[str] = []
    state_messages: list[BaseMessage] = []

    try:
        async for mode, payload in graph.astream(
            {"messages": messages},
            config=config,
            stream_mode=["messages", "updates", "values"],
        ):
            if mode == "messages":
                chunk, metadata = payload
                if metadata.get("langgraph_node") != "model":
                    continue
                text = _content_text(chunk.content)
                if text:
                    buffered_tokens.append(text)
                continue

            if mode == "values" and isinstance(payload, dict):
                current_messages = payload.get("messages")
                if isinstance(current_messages, list):
                    state_messages = current_messages
                continue

            if mode != "updates" or not isinstance(payload, dict):
                continue
            model_update = payload.get("model")
            if not isinstance(model_update, dict):
                continue
            updated_messages = model_update.get("messages")
            if not isinstance(updated_messages, list) or not updated_messages:
                continue
            final_message = updated_messages[-1]
            if not isinstance(final_message, AIMessage):
                continue
            if final_message.tool_calls:
                buffered_tokens.clear()
                continue
            for token in buffered_tokens:
                yield AgentStreamEvent("token", token)
            buffered_tokens.clear()

        if tracker.trimmed_messages:
            yield AgentStreamEvent("context_notice", trimmed_messages=tracker.trimmed_messages)
        summary = _summary_from_state(
            state_messages,
            previous_summary=context.previous_summary,
            previous_boundary=context.summary_through_sequence,
        )
        if summary:
            yield AgentStreamEvent("summary", summary[0], summary_through_sequence=summary[1])
    except Exception as exc:
        translated = translate_model_error_chain(exc)
        if translated is not None:
            raise translated from exc
        raise
