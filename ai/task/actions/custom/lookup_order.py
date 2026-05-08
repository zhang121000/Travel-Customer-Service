from ..base import Action, ActionResult
from .shared import fetch_order, _build_order_summary
from ....domain.state import DialogueState


class LookupOrderAction(Action):
    name = "action_lookup_order"

    async def run(self, state: DialogueState, **kwargs: object) -> ActionResult:
        order_no = str(state.get_slot("order_no") or "").strip()
        payload = await fetch_order(order_no)

        if payload is None:
            return ActionResult(slot_updates={
                "order_status": "查询失败",
                "order_summary": "暂时无法查到该订单信息，请稍后再试。",
            })

        return ActionResult(slot_updates={
            "order_status": payload.get("status_code") or "未知",
            "order_summary": _build_order_summary(payload),
        })
