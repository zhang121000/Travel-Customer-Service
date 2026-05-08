from typing import Any

from ..base import Action, ActionResult
from ....domain.state import DialogueState


class ActionListen(Action):
    name = "action_listen"

    async def run(self, state: DialogueState, **kwargs: Any) -> ActionResult:
        return ActionResult()
