from __future__ import annotations

from typing import Any, List, Optional, Sequence

from langchain_core.callbacks import (
    AsyncCallbackManagerForLLMRun,
    CallbackManagerForLLMRun,
)
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
)
from langchain_core.outputs import ChatGeneration, ChatResult

from ..llm.client import ChatMessage, get_llm_client
from ..conf.config import get_config


class HttpLLMChatModel(BaseChatModel):
    """LangChain-compatible wrapper around HttpLLMClient.

    Preserves the ``prompt | llm | parser`` chain pattern while routing
    all LLM calls through the single HttpLLMClient with retry/backoff.
    """

    model_config = {"arbitrary_types_allowed": True}

    @property
    def _llm_type(self) -> str:
        return "http-llm-client"

    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> ChatResult:
        raise NotImplementedError("Use async version (_agenerate)")

    async def _agenerate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[AsyncCallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> ChatResult:
        client = get_llm_client()
        response = await client.chat_completion(
            self._convert_messages(messages),
            temperature=kwargs.get("temperature", get_config().llm.temperature),
        )
        message = AIMessage(content=response.content)
        generation = ChatGeneration(message=message)
        return ChatResult(generations=[generation])

    @staticmethod
    def _convert_messages(messages: List[BaseMessage]) -> List[ChatMessage]:
        role_map = {
            "system": "system",
            "human": "user",
            "ai": "assistant",
        }
        return [
            ChatMessage(
                role=role_map.get(msg.type, "user"),
                content=_string_content(msg.content),
            )
            for msg in messages
        ]


def _string_content(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                parts.append(str(item.get("text", "")))
        return "".join(parts)
    return str(content)


llm: BaseChatModel = HttpLLMChatModel()
