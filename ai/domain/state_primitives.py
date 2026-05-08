from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List

from .message import BotMessage, Message, MessageObject


@dataclass(slots=True)
class Turn:
    turn_id: str
    input_message: Message
    assistant_messages: List[BotMessage] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "turn_id": self.turn_id,
            "input_message": self.input_message.to_dict(),
            "assistant_messages": [m.to_dict() for m in self.assistant_messages],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Turn":
        return cls(
            turn_id=data["turn_id"],
            input_message=Message.from_dict(data["input_message"]),
            assistant_messages=[BotMessage.from_dict(m) for m in data.get("assistant_messages", [])],
        )


@dataclass(slots=True)
class Session:
    session_id: str
    started_at: float = field(default_factory=time.time)
    last_activity_at: float = field(default_factory=time.time)
    closed_at: float | None = None
    turns: List[Turn] = field(default_factory=list)

    def is_closed(self) -> bool:
        return self.closed_at is not None

    def append_turn(self, turn: Turn) -> None:
        self.turns.append(turn)
        self.last_activity_at = time.time()

    def close(self) -> None:
        if self.closed_at is None:
            self.closed_at = time.time()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "started_at": self.started_at,
            "last_activity_at": self.last_activity_at,
            "closed_at": self.closed_at,
            "turns": [t.to_dict() for t in self.turns],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Session":
        return cls(
            session_id=data["session_id"],
            started_at=data.get("started_at", time.time()),
            last_activity_at=data.get("last_activity_at", time.time()),
            closed_at=data.get("closed_at"),
            turns=[Turn.from_dict(t) for t in data.get("turns", [])],
        )


@dataclass(slots=True)
class FocusedObject:
    type: str
    id: str
    title: str = ""
    attributes: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_message_object(cls, message_object: MessageObject) -> "FocusedObject":
        return cls(
            type=message_object.type,
            id=message_object.id,
            title=message_object.title,
            attributes=dict(message_object.attributes),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {"type": self.type, "id": self.id, "title": self.title, "attributes": dict(self.attributes)}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "FocusedObject":
        return cls(
            type=data["type"],
            id=data["id"],
            title=data.get("title", ""),
            attributes=dict(data.get("attributes", {})),
        )
