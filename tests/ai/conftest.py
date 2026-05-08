from __future__ import annotations

import pytest

from ai.domain.message import Message, MessageType
from ai.domain.state import DialogueState
from ai.domain.state_primitives import Session, Turn
from ai.llm.interface import ChatMessage, ChatCompletionResponse


class MockLLMClient:
    """Controlled-response LLM client for tests."""

    def __init__(self, responses: list[str] | None = None):
        self.responses = responses or []
        self.calls: list[list[ChatMessage]] = []

    async def chat_completion(
        self, messages, model=None, temperature=None, max_tokens=None, response_format=None,
    ) -> ChatCompletionResponse:
        self.calls.append(messages)
        content = self.responses.pop(0) if self.responses else "{}"
        return ChatCompletionResponse(content=content, model="test-model", usage={})

    async def stream_chat_completion(self, messages, model=None, temperature=None, max_tokens=None):
        self.calls.append(messages)
        content = self.responses.pop(0) if self.responses else ""
        for char in content:
            yield char

    async def close(self): ...


@pytest.fixture
def mock_llm():
    return MockLLMClient()


@pytest.fixture
def sample_state():
    state = DialogueState(sender_id="test_user_1")
    state.start_session("test_session_1")
    state.start_new_task("order_query", "collect_order_no")
    return state


@pytest.fixture
def sample_message():
    return Message(
        message_id="msg_001",
        sender_id="test_user_1",
        type=MessageType.TEXT,
        text="查询订单ORD20240501010",
    )


@pytest.fixture
def chitchat_message():
    return Message(
        message_id="msg_002",
        sender_id="test_user_1",
        type=MessageType.TEXT,
        text="今天天气怎么样",
    )
