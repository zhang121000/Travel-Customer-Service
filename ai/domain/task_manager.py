from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, List, Optional

from .contexts import TaskContext, SystemContext


@dataclass(slots=True)
class TaskManager:
    active_task: TaskContext | None = None
    paused_tasks: List[TaskContext] = field(default_factory=list)
    active_system_flow: SystemContext | None = None

    @property
    def current_context(self) -> TaskContext | SystemContext | None:
        return self.active_system_flow or self.active_task

    def to_dict(self) -> dict[str, Any]:
        return {
            "active_task": self.active_task.to_dict() if self.active_task is not None else None,
            "paused_tasks": [t.to_dict() for t in self.paused_tasks],
            "active_system_flow": self.active_system_flow.to_dict() if self.active_system_flow is not None else None,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TaskManager":
        tm = cls()
        raw_task = data.get("active_task")
        tm.active_task = TaskContext.from_dict(raw_task) if raw_task is not None else None
        tm.paused_tasks = [TaskContext.from_dict(t) for t in data.get("paused_tasks", [])]
        raw_sys = data.get("active_system_flow")
        tm.active_system_flow = SystemContext.from_dict(raw_sys) if raw_sys is not None else None
        return tm

    def start_new_task(self, flow_id: str, step_id: str) -> TaskContext:
        task = TaskContext(flow_id=flow_id, step_id=step_id)
        self.active_task = task
        return task

    def pause_active_task(self) -> Optional[TaskContext]:
        task = self.active_task
        if task is None:
            return None
        self.active_system_flow = None
        self.active_task = None
        self.paused_tasks.append(task)
        return task

    def resume_task(self, flow_id: str | None = None) -> Optional[TaskContext]:
        if not self.paused_tasks:
            return None
        if flow_id is not None:
            for i in range(len(self.paused_tasks) - 1, -1, -1):
                if self.paused_tasks[i].flow_id == flow_id:
                    task = self.paused_tasks.pop(i)
                    self.active_task = task
                    return task
            return None
        task = self.paused_tasks.pop()
        self.active_task = task
        return task

    def cancel_active_task(self) -> Optional[TaskContext]:
        self.active_system_flow = None
        task = self.active_task
        self.active_task = None
        return task

    def activate_system_flow(self, ctx: SystemContext) -> None:
        self.active_system_flow = ctx

    def end_system_flow(self) -> Optional[SystemContext]:
        ctx = self.active_system_flow
        self.active_system_flow = None
        return ctx

    def set_slot(self, name: str, value: Any) -> None:
        if self.active_task is not None:
            self.active_task.slots[name] = value

    def get_slot(self, name: str, default: Any = None) -> Any:
        if self.active_task is None:
            return default
        return self.active_task.slots.get(name, default)

    def get_slot_from_task(self, task: TaskContext | None, name: str, default: Any = None) -> Any:
        if task is None:
            return default
        return task.slots.get(name, default)

    def visible_slots(self) -> dict[str, Any]:
        if self.active_task is None:
            return {}
        return dict(self.active_task.slots)

    def current_context_data(self) -> dict[str, Any]:
        ctx = self.current_context
        return ctx.context_dict() if ctx is not None else {}

    def current_flow_id(self) -> str | None:
        ctx = self.current_context
        return ctx.flow_id if ctx else None

    def current_step_id(self) -> str | None:
        ctx = self.current_context
        return ctx.step_id if ctx else None

    def update_current_step(self, step_id: str | None) -> None:
        ctx = self.current_context
        if ctx is not None and step_id is not None:
            ctx.step_id = step_id

    def reset_runtime_state(self) -> None:
        self.active_task = None
        self.paused_tasks = []
        self.active_system_flow = None
