from __future__ import annotations

from dataclasses import dataclass, field

from ..domain.message import Message, MessageType
from ..domain.state import DialogueState, Turn


@dataclass(slots=True)
class KnowledgeContext:
    user_message: str = ""
    intent: str | None = None
    focused_object_type: str | None = None
    order_no: str | None = None
    product_id: str | None = None
    user_id: int | None = None
    has_explicit_query: bool = False
    recent_turns: list[Turn] = field(default_factory=list)
    parsed_transport: dict | None = None
    parsed_area: dict | None = None


def _safe_int(value: str | None) -> int | None:
    if not value:
        return None
    try:
        return int(value)
    except (ValueError, TypeError):
        return None


class KnowledgeContextBuilder:
    def build(
        self,
        message: Message,
        state: DialogueState,
        *,
        intent: str | None = None,
    ) -> KnowledgeContext:
        has_explicit_query = (
            message.type is MessageType.TEXT
            and (message.text or "").strip() != ""
        )

        focused_object = state.focused_object
        order_no = None
        product_id = None
        focused_object_type = None
        if focused_object is not None:
            focused_object_type = focused_object.type
            if focused_object_type == "order":
                order_no = focused_object.id
            elif focused_object_type == "product":
                product_id = focused_object.id

        return KnowledgeContext(
            user_message=(message.text or "").strip(),
            intent=intent,
            focused_object_type=focused_object_type,
            order_no=order_no,
            product_id=product_id,
            user_id=_safe_int(state.sender_id),
            has_explicit_query=has_explicit_query,
            recent_turns=state.current_session_turns(),
        )
