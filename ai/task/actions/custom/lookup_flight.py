from ..base import Action, ActionResult
from .shared import fetch_flights, fetch_trains
from ....domain.state import DialogueState


class LookupFlightAction(Action):
    name = "action_lookup_flight"

    async def run(self, state: DialogueState, **kwargs: object) -> ActionResult:
        departure = str(state.get_slot("departure") or "").strip()
        arrival = str(state.get_slot("arrival") or "").strip()
        date = str(state.get_slot("date") or "").strip()

        if not departure or not arrival:
            return ActionResult(slot_updates={
                "flight_results": "请提供出发地和目的地。",
            })

        rows = await fetch_flights(departure=departure, arrival=arrival, date=date)

        if not rows:
            return ActionResult(slot_updates={
                "flight_results": "抱歉，未找到符合条件的航班。",
            })

        lines = []
        for r in rows:
            lines.append(
                f"{r.get('flight_no', '')} {r.get('departure_city', '')}→{r.get('arrival_city', '')} "
                f"出发：{r.get('departure_time', '')} 到达：{r.get('arrival_time', '')} "
                f"{r.get('cabin_class_code', '')} ¥{r.get('sale_price_amount', '')}"
            )
        return ActionResult(slot_updates={
            "flight_results": "\n".join(lines),
        })
