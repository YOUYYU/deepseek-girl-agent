import pytest
from langchain.agents import create_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage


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
