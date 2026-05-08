from ..base import Action, ActionResult
from .shared import fetch_trip_info
from ....domain.state import DialogueState


class LookupTripAction(Action):
    name = "action_lookup_trip"

    async def run(self, state: DialogueState, **kwargs: object) -> ActionResult:
        order_no = str(state.get_slot("order_no") or "").strip()
        payload = await fetch_trip_info(order_no)

        if payload is None:
            return ActionResult(slot_updates={
                "trip_info": "暂时无法查到该订单的出行信息，请稍后再试。",
            })

        schedules = payload.get("schedules", [])
        if not schedules:
            return ActionResult(slot_updates={"trip_info": "该订单暂无出行行程信息。"})

        lines = []
        for i, s in enumerate(schedules, 1):
            parts = [f"{i}. {s.get('product_name', '')}"]
            if s.get("travel_time"):
                parts.append(f"出发：{s['travel_time']}")
            if s.get("travel_end_time"):
                parts.append(f"到达：{s['travel_end_time']}")
            parts.append(f"状态：{s.get('status', '')}")
            lines.append(" | ".join(parts))
        trip_info = "\n".join(lines)
        return ActionResult(slot_updates={"trip_info": trip_info})
