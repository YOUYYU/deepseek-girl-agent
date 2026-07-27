import pytest
from langchain.agents import create_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage

from app.agent.graph import (
    SUMMARY_PREFIX,
    _metadata_request_id,
    _summary_from_state,
    _trim_complete_turns,
)
from app.agent.tools import calculate


class ToolCapableFakeModel(FakeMessagesListChatModel):
    def bind_tools(self, tools: object, **kwargs: object) -> "ToolCapableFakeModel":
        del tools, kwargs
        return self


def test_empty_checkpoint_metadata_has_no_request_id() -> None:
    assert _metadata_request_id(None) is None
    assert _metadata_request_id({}) is None
    assert _metadata_request_id({"request_id": "request-1"}) == "request-1"


def test_summary_boundary_advances_once_to_the_last_removed_sequence() -> None:
    messages = [
        HumanMessage(
            content=f"{SUMMARY_PREFIX}new durable summary",
            additional_kwargs={"lc_source": "summarization"},
        ),
        HumanMessage(content="retained user", additional_kwargs={"lc_sequence": 11}),
        AIMessage(content="retained assistant", additional_kwargs={"lc_sequence": 12}),
    ]

    assert _summary_from_state(
        messages,
        previous_summary="old summary",
        previous_boundary=4,
    ) == ("new durable summary", 10)
    assert (
        _summary_from_state(
            messages,
            previous_summary="new durable summary",
            previous_boundary=10,
        )
        is None
    )


def test_emergency_trim_keeps_complete_recent_turns() -> None:
    messages = [
        HumanMessage(content="old user " * 200),
        AIMessage(content="old assistant " * 200),
        HumanMessage(content="recent user " * 200),
        AIMessage(content="recent assistant " * 200),
    ]

    trimmed = _trim_complete_turns(messages, max_tokens=300)

    assert [message.content for message in trimmed] == [
        messages[2].content,
        messages[3].content,
    ]


@pytest.mark.asyncio
async def test_langgraph_multimode_stream_contract() -> None:
    model = FakeMessagesListChatModel(responses=[AIMessage(content="offline reply")])
    graph = create_agent(model=model, tools=[], system_prompt="Offline contract test")

    message_chunks: list[str] = []
    model_updates: list[AIMessage] = []
    state_messages: list[object] = []
    async for mode, payload in graph.astream(
        {"messages": [HumanMessage(content="hello")]},
        stream_mode=["messages", "updates", "values"],
    ):
        if mode == "messages":
            chunk, metadata = payload
            assert metadata["langgraph_node"] == "model"
            if isinstance(chunk.content, str):
                message_chunks.append(chunk.content)
        elif mode == "updates":
            update = payload.get("model")
            if isinstance(update, dict) and update.get("messages"):
                final = update["messages"][-1]
                if isinstance(final, AIMessage):
                    model_updates.append(final)
        elif mode == "values":
            state_messages = payload.get("messages", [])

    assert "".join(message_chunks) == "offline reply"
    assert len(model_updates) == 1
    assert model_updates[0].content == "offline reply"
    assert model_updates[0].tool_calls == []
    assert isinstance(state_messages[-1], AIMessage)
    assert state_messages[-1].content == "offline reply"


@pytest.mark.asyncio
async def test_tool_call_stream_finishes_with_a_plain_model_message() -> None:
    model = ToolCapableFakeModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "calculate",
                        "args": {"expression": "2 + 3 * 4"},
                        "id": "offline-call",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(content="The answer is 14."),
        ]
    )
    graph = create_agent(model=model, tools=[calculate], system_prompt="Offline contract test")

    model_updates: list[AIMessage] = []
    async for mode, payload in graph.astream(
        {"messages": [HumanMessage(content="calculate it")]},
        stream_mode=["messages", "updates"],
    ):
        if mode != "updates":
            continue
        update = payload.get("model")
        if isinstance(update, dict) and update.get("messages"):
            final = update["messages"][-1]
            if isinstance(final, AIMessage):
                model_updates.append(final)

    assert len(model_updates) == 2
    assert model_updates[0].tool_calls[0]["name"] == "calculate"
    assert model_updates[1].tool_calls == []
    assert model_updates[1].content == "The answer is 14."
