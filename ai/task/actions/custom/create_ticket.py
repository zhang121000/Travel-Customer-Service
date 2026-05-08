from ..base import Action, ActionResult
from ....domain.state import DialogueState
from ....knowledge.ticket import create_ticket


class CreateTicketAction(Action):
    name = "action_create_ticket"

    async def run(self, state: DialogueState, **kwargs: object) -> ActionResult:
        sender_id = state.sender_id
        ticket_type = str(state.get_slot("ticket_type") or "其他").strip()
        description = str(state.get_slot("description") or "").strip()
        order_no_raw = str(state.get_slot("order_no") or "").strip()
        order_no = None if order_no_raw.lower() in ("", "无", "none", "没有") else order_no_raw

        try:
            user_id = int(sender_id)
        except ValueError:
            return ActionResult(slot_updates={"ticket_result": "用户ID无效。"})

        result = await create_ticket(
            user_id=user_id,
            ticket_type=ticket_type,
            description=description,
            order_no=order_no,
        )
        return ActionResult(slot_updates={"ticket_result": result["message"]})
