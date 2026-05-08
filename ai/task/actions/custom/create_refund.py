from ..base import Action, ActionResult
from ....domain.state import DialogueState
from ....knowledge.refund import create_refund_request


class CreateRefundAction(Action):
    name = "action_create_refund"

    async def run(self, state: DialogueState, **kwargs: object) -> ActionResult:
        sender_id = state.sender_id
        order_no = str(state.get_slot("order_no") or "").strip()
        reason = str(state.get_slot("reason") or "").strip()

        if not order_no:
            return ActionResult(slot_updates={"refund_result": "订单号不能为空。"})

        try:
            user_id = int(sender_id)
        except ValueError:
            return ActionResult(slot_updates={"refund_result": "用户ID无效。"})

        result = await create_refund_request(
            user_id=user_id,
            order_no=order_no,
            reason=reason or "未说明原因",
        )
        return ActionResult(slot_updates={"refund_result": result["message"]})
