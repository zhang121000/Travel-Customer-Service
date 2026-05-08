from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .message import Message
from .state_primitives import Turn
from .session_manager import SessionManager


@dataclass(slots=True)
class TurnManager:
    pending_turn: Turn | None = None

    def begin_turn(self, message: Message, session_manager: SessionManager) -> Turn:
        session = session_manager.current_session()
        turn = Turn(
            turn_id=f"{session.session_id}:{message.message_id}",
            input_message=message,
        )
        self.pending_turn = turn
        return turn

    def commit_pending_turn(self, session_manager: SessionManager) -> Optional[Turn]:
        if self.pending_turn is None:
            return None
        session_manager.append_turn(self.pending_turn)
        committed = self.pending_turn
        self.pending_turn = None
        return committed
