import copy
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .message import BotMessage, Message, MessageType, MessageObject
from .contexts import TaskContext, SystemContext
from .state_primitives import Turn, Session, FocusedObject
from .session_manager import SessionManager
from .task_manager import TaskManager
from .turn_manager import TurnManager


# Re-export primitives for backward compatibility
__all__ = ["Turn", "Session", "FocusedObject", "DialogueState"]


@dataclass(slots=True)
class DialogueState:
    """Central dialogue state — facade over SessionManager, TaskManager, TurnManager."""

    sender_id: str
    focused_object: FocusedObject | None = None
    latest_action_name: str | None = None

    _sessions: SessionManager = field(default_factory=SessionManager)
    _tasks: TaskManager = field(default_factory=TaskManager)
    _turns: TurnManager = field(default_factory=TurnManager)

    # --- Task delegation (delegates to TaskManager) ---

    @property
    def active_task(self) -> TaskContext | None:
        return self._tasks.active_task

    @active_task.setter
    def active_task(self, value: TaskContext | None) -> None:
        self._tasks.active_task = value

    @property
    def paused_tasks(self) -> List[TaskContext]:
        return self._tasks.paused_tasks

    @paused_tasks.setter
    def paused_tasks(self, value: List[TaskContext]) -> None:
        self._tasks.paused_tasks = value

    @property
    def active_system_flow(self) -> SystemContext | None:
        return self._tasks.active_system_flow

    @active_system_flow.setter
    def active_system_flow(self, value: SystemContext | None) -> None:
        self._tasks.active_system_flow = value

    @property
    def current_context(self) -> TaskContext | SystemContext | None:
        return self._tasks.current_context

    def start_new_task(self, flow_id: str, step_id: str) -> TaskContext:
        return self._tasks.start_new_task(flow_id, step_id)

    def pause_active_task(self) -> Optional[TaskContext]:
        return self._tasks.pause_active_task()

    def resume_task(self, flow_id: str | None = None) -> Optional[TaskContext]:
        return self._tasks.resume_task(flow_id)

    def cancel_active_task(self) -> Optional[TaskContext]:
        return self._tasks.cancel_active_task()

    def activate_system_flow(self, ctx: SystemContext) -> None:
        self._tasks.activate_system_flow(ctx)

    def end_system_flow(self) -> Optional[SystemContext]:
        return self._tasks.end_system_flow()

    def set_slot(self, name: str, value: Any) -> None:
        self._tasks.set_slot(name, value)

    def get_slot(self, name: str, default: Any = None) -> Any:
        return self._tasks.get_slot(name, default)

    def get_slot_from_task(self, task: TaskContext | None, name: str, default: Any = None) -> Any:
        return self._tasks.get_slot_from_task(task, name, default)

    def visible_slots(self) -> Dict[str, Any]:
        return self._tasks.visible_slots()

    def current_context_data(self) -> Dict[str, Any]:
        return self._tasks.current_context_data()

    def current_flow_id(self) -> str | None:
        return self._tasks.current_flow_id()

    def current_step_id(self) -> str | None:
        return self._tasks.current_step_id()

    def update_current_step(self, step_id: str | None) -> None:
        self._tasks.update_current_step(step_id)

    # --- Session delegation (delegates to SessionManager) ---

    @property
    def sessions(self) -> List[Session]:
        return self._sessions.sessions

    @sessions.setter
    def sessions(self, value: List[Session]) -> None:
        self._sessions.sessions = value

    @property
    def current_session_id(self) -> str | None:
        return self._sessions.current_session_id

    @current_session_id.setter
    def current_session_id(self, value: str | None) -> None:
        self._sessions.current_session_id = value

    def current_session(self) -> Optional[Session]:
        return self._sessions.current_session()

    def start_session(self, session_id: str | None = None) -> Session:
        return self._sessions.start_session(session_id, self.sender_id)

    def close_current_session(self) -> Optional[Session]:
        return self._sessions.close_current_session()

    def ensure_active_session(self) -> Session:
        return self._sessions.ensure_active_session(self.sender_id)

    def current_session_turns(self) -> List[Turn]:
        return self._sessions.current_session_turns()

    def recent_turns(self, max_turns: int | None = None) -> List[Turn]:
        return self._sessions.recent_turns(max_turns)

    # --- Turn delegation (delegates to TurnManager) ---

    @property
    def pending_turn(self) -> Turn | None:
        return self._turns.pending_turn

    @pending_turn.setter
    def pending_turn(self, value: Turn | None) -> None:
        self._turns.pending_turn = value

    def begin_turn(self, message: Message) -> Turn:
        return self._turns.begin_turn(message, self._sessions)

    def commit_pending_turn(self) -> Optional[Turn]:
        return self._turns.commit_pending_turn(self._sessions)

    # --- Focused object ---

    def set_focused_object(self, message_object: MessageObject | None) -> None:
        if message_object is None:
            return
        self.focused_object = FocusedObject.from_message_object(message_object)

    def reset_runtime_state_for_new_session(self) -> None:
        self._tasks.reset_runtime_state()
        self.focused_object = None
        self.latest_action_name = None

    # --- Serialization ---

    def clone(self) -> "DialogueState":
        return copy.deepcopy(self)

    def to_dict(self) -> Dict[str, Any]:
        data = {
            "sender_id": self.sender_id,
            "focused_object": self.focused_object.to_dict() if self.focused_object is not None else None,
            "latest_action_name": self.latest_action_name,
        }
        data.update(self._tasks.to_dict())
        data.update(self._sessions.to_dict())
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DialogueState":
        state = cls(sender_id=data["sender_id"])
        state._tasks = TaskManager.from_dict(data)
        state._sessions = SessionManager.from_dict(data)
        raw_fo = data.get("focused_object")
        state.focused_object = FocusedObject.from_dict(raw_fo) if raw_fo is not None else None
        state.latest_action_name = data.get("latest_action_name")
        return state
