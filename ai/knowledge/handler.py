from __future__ import annotations

import asyncio

from ..domain.message import BotMessage, Message
from ..domain.state import DialogueState
from .context_builder import KnowledgeContextBuilder
from .planner import KnowledgePlanner
from .provider import KnowledgeProvider, KnowledgeProviderRegistry
from .responder import KnowledgeResponder

_TRANSPORT_PROVIDER_IDS = {"db.flight", "db.train", "db.bus", "db.transfer"}
_AREA_PROVIDER_IDS = {"db.hotel", "db.scenic", "db.transfer"}


class KnowledgeHandler:
    def __init__(
        self,
        *,
        responder: KnowledgeResponder,
        providers: list[KnowledgeProvider],
        context_builder: KnowledgeContextBuilder | None = None,
        planner: KnowledgePlanner | None = None,
    ) -> None:
        self.responder = responder
        self.registry = KnowledgeProviderRegistry(providers)
        self.context_builder = context_builder or KnowledgeContextBuilder()
        self.planner = planner or KnowledgePlanner()

    async def handle(
        self,
        *,
        message: Message,
        state: DialogueState,
        intent: str | None = None,
    ) -> list[BotMessage]:
        context = self.context_builder.build(message, state, intent=intent)
        plan = self.planner.plan(context)

        provider_ids = plan.provider_ids

        # Pre-parse transport/area queries once to avoid duplicate LLM calls
        needs_transport = any(pid in _TRANSPORT_PROVIDER_IDS for pid in provider_ids)
        needs_area = any(pid in _AREA_PROVIDER_IDS for pid in provider_ids)

        if needs_transport:
            from .provider import _parse_transport_query
            context.parsed_transport = await _parse_transport_query(context.user_message)

        if needs_area:
            from .provider import _parse_area_query
            context.parsed_area = await _parse_area_query(context.user_message)

        # Run providers concurrently
        async def _retrieve(pid: str) -> list:
            provider = self.registry.get(pid)
            if provider is None:
                return []
            return await provider.retrieve(context.user_message, context)

        results = await asyncio.gather(*(_retrieve(pid) for pid in provider_ids))
        chunks = [c for group in results for c in group]
        return await self.responder.respond(context, chunks)
