import pytest
from langchain.agents import create_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage

from app.agent.tools import calculate


class ToolCapableFakeModel(FakeMessagesListChatModel):
    def bind_tools(self, tools: object, **kwargs: object) -> "ToolCapableFakeModel":
        del tools, kwargs
        return self


@pytest.mark.asyncio
async def test_langgraph_multimode_stream_contract() -> None:
    model = FakeMessagesListChatModel(responses=[AIMessage(content="offline reply")])
    graph = create_agent(model=model, tools=[], system_prompt="Offline contract test")

    message_chunks: list[str] = []
    model_updates: list[AIMessage] = []
    async for mode, payload in graph.astream(
        {"messages": [HumanMessage(content="hello")]},
        stream_mode=["messages", "updates"],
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

    assert "".join(message_chunks) == "offline reply"
    assert len(model_updates) == 1
    assert model_updates[0].content == "offline reply"
    assert model_updates[0].tool_calls == []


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
