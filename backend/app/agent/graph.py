import re
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Literal

from langchain.agents import create_agent
from langchain.agents.middleware import (
    ModelCallLimitMiddleware,
    SummarizationMiddleware,
    ToolCallLimitMiddleware,
)
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from sqlalchemy import select

from ..catalog import get_model_catalog
from ..database import session_factory
from ..models import ChatMessage, ConversationState, MessageRole, MessageStatus, User
from .llm import get_llm_for_user, translate_model_error
from .prompt import SYSTEM_PROMPT
from .tools import AGENT_TOOLS

MAX_CONTEXT_MESSAGES = 100
MAX_SUMMARY_LENGTH = 12000
SUMMARY_PREFIX = "Here is a summary of the conversation to date:\n\n"
_SECRET_PATTERNS = (
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~-]+"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{8,}\b"),
    re.compile(r"(?i)(api[_ -]?key\s*[:=]\s*)\S+"),
)


@dataclass(frozen=True, slots=True)
class AgentStreamEvent:
    kind: Literal["token", "summary"]
    content: str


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


async def _conversation_context(user: User, current_message: str) -> list[BaseMessage]:
    async with session_factory() as session:
        state = await session.get(ConversationState, user.id)
        summary_through = state.summary_through_sequence if state is not None else 0
        stored = (
            await session.scalars(
                select(ChatMessage)
                .where(
                    ChatMessage.user_id == user.id,
                    ChatMessage.status == MessageStatus.COMPLETED,
                    ChatMessage.sequence > summary_through,
                    ChatMessage.role.in_([MessageRole.USER, MessageRole.ASSISTANT]),
                )
                .order_by(ChatMessage.sequence.desc())
                .limit(MAX_CONTEXT_MESSAGES)
            )
        ).all()

    messages: list[BaseMessage] = []
    if state is not None and state.summary:
        messages.append(
            HumanMessage(
                content=f"{SUMMARY_PREFIX}{state.summary}",
                additional_kwargs={"lc_source": "summarization"},
            )
        )
    for item in reversed(stored):
        if item.role == MessageRole.USER:
            messages.append(HumanMessage(content=item.content))
        elif item.role == MessageRole.ASSISTANT:
            messages.append(AIMessage(content=item.content))
    messages.append(HumanMessage(content=current_message))
    return messages


def _summary_from_state(messages: list[BaseMessage]) -> str | None:
    for message in messages:
        if message.additional_kwargs.get("lc_source") != "summarization":
            continue
        content = _content_text(message.content)
        if content.startswith(SUMMARY_PREFIX):
            content = content[len(SUMMARY_PREFIX) :]
        summary = _redact_summary(content)
        if summary:
            return summary
    return None


async def stream_agent_events(
    user: User,
    request_id: uuid.UUID,
    current_message: str,
    checkpointer: AsyncPostgresSaver,
) -> AsyncIterator[AgentStreamEvent]:
    llm = get_llm_for_user(user)
    context_window = _catalog_context_window(user.deepseek_model)
    summary_threshold = max(8192, int(context_window * 0.75))
    middleware = [
        SummarizationMiddleware(
            model=llm,
            trigger=("tokens", summary_threshold),
            keep=("messages", 20),
            trim_tokens_to_summarize=min(12000, summary_threshold // 2),
        ),
        ModelCallLimitMiddleware(run_limit=8, exit_behavior="error"),
        ToolCallLimitMiddleware(run_limit=15, exit_behavior="error"),
    ]
    graph = create_agent(
        model=llm,
        tools=AGENT_TOOLS,
        system_prompt=SYSTEM_PROMPT,
        middleware=middleware,
        checkpointer=checkpointer,
        name="whale_girl_agent",
    )
    config = {
        "configurable": {
            "thread_id": str(user.id),
            "checkpoint_ns": str(request_id),
        }
    }
    messages = await _conversation_context(user, current_message)
    buffered_tokens: list[str] = []

    try:
        async for mode, payload in graph.astream(
            {"messages": messages},
            config=config,
            stream_mode=["messages", "updates"],
        ):
            if mode == "messages":
                chunk, metadata = payload
                if metadata.get("langgraph_node") != "model":
                    continue
                text = _content_text(chunk.content)
                if text:
                    buffered_tokens.append(text)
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

        snapshot = await graph.aget_state(config)
        state_messages = snapshot.values.get("messages", [])
        if isinstance(state_messages, list):
            summary = _summary_from_state(state_messages)
            if summary:
                yield AgentStreamEvent("summary", summary)
    except Exception as exc:
        if exc.__class__.__module__.startswith(("openai", "httpx")):
            raise translate_model_error(exc) from exc
        raise
