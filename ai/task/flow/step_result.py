from dataclasses import dataclass, field
from typing import Any, Dict


@dataclass(slots=True)
class FlowContinue:
    has_flow_ended: bool = False


@dataclass(slots=True)
class FlowPause:
    action_name: str
    action_kwargs: Dict[str, Any] = field(default_factory=dict)


FlowStepResult = FlowContinue | FlowPause
