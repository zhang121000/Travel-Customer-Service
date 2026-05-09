from __future__ import annotations

import re
from typing import Any

from langchain_core.output_parsers import StrOutputParser

from ..domain.message import BotMessage
from .context_builder import KnowledgeContext
from .provider import KnowledgeChunk
from ..prompts import load_prompt_template
from ..prompts.transcript import TranscriptBuilder

_META_DIRECTIVE_PATTERN = re.compile(r"（[^）]*(?:语气|融入|避免|提示|注意|建议|切换|自然)[^）]*）")


class KnowledgeResponder:
    def __init__(self, *, llm: Any, transcript_builder: TranscriptBuilder | None = None) -> None:
        self.llm = llm
        self.transcript_builder = transcript_builder or TranscriptBuilder()
        self.output_parser = StrOutputParser()
        self.response_prompt = load_prompt_template("knowledge/response")
        self.greeting_prompt = load_prompt_template("knowledge/greeting_response")

    async def respond(
        self,
        context: KnowledgeContext,
        chunks: list[KnowledgeChunk],
    ) -> list[BotMessage]:
        knowledge_content = "\n\n".join(chunk.content for chunk in chunks)
        history = self.transcript_builder.build_transcript(context.recent_turns)

        if not context.has_explicit_query:
            return await self._respond_with_greeting(knowledge_content)

        chain = self.response_prompt | self.llm | self.output_parser
        text = await chain.ainvoke({
            "knowledge_content": knowledge_content,
            "history": history,
            "user_message": context.user_message,
        })
        text = self._strip_meta_directives(text)
        return [BotMessage(text=text.strip() or "抱歉，我暂时没有找到相关信息。")]

    async def _respond_with_greeting(self, knowledge_content: str) -> list[BotMessage]:
        chain = self.greeting_prompt | self.llm | self.output_parser
        text = await chain.ainvoke({"knowledge_content": knowledge_content})
        text = self._strip_meta_directives(text)
        return [BotMessage(text=text.strip() or "已收到信息，你想了解什么？")]

    @staticmethod
    def _strip_meta_directives(text: str) -> str:
        return _META_DIRECTIVE_PATTERN.sub("", text)
