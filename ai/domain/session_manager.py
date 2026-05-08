from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .state_primitives import Session, Turn


@dataclass(slots=True)
class SessionManager:
    sessions: List[Session] = field(default_factory=list)
    current_session_id: str | None = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "sessions": [s.to_dict() for s in self.sessions],
            "current_session_id": self.current_session_id,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SessionManager":
        return cls(
            sessions=[Session.from_dict(s) for s in data.get("sessions", [])],
            current_session_id=data.get("current_session_id"),
        )

    def current_session(self) -> Optional[Session]:
        if self.current_session_id is None:
            return None
        for session in reversed(self.sessions):
            if session.session_id == self.current_session_id:
                return session
        return None

    def start_session(self, session_id: str | None = None, sender_id: str = "") -> Session:
        session = Session(
            session_id=session_id or f"{sender_id}:session:{len(self.sessions) + 1}"
        )
        self.sessions.append(session)
        self.current_session_id = session.session_id
        return session

    def close_current_session(self) -> Optional[Session]:
        session = self.current_session()
        if session is None:
            return None
        session.close()
        self.current_session_id = None
        return session

    def ensure_active_session(self, sender_id: str = "") -> Session:
        session = self.current_session()
        if session is not None and not session.is_closed():
            return session
        return self.start_session(sender_id=sender_id)

    def current_session_turns(self) -> List[Turn]:
        session = self.current_session()
        return list(session.turns) if session else []

    def recent_turns(self, max_turns: int | None = None) -> List[Turn]:
        turns = self.current_session_turns()
        return turns if max_turns is None else turns[-max_turns:]

    def append_turn(self, turn: Turn) -> None:
        session = self.ensure_active_session()
        session.append_turn(turn)
