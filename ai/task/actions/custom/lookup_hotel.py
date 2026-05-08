from ..base import Action, ActionResult
from .shared import fetch_hotels
from ....domain.state import DialogueState


class LookupHotelAction(Action):
    name = "action_lookup_hotel"

    async def run(self, state: DialogueState, **kwargs: object) -> ActionResult:
        area = str(state.get_slot("area") or "").strip()
        star_raw = state.get_slot("star")
        star = None
        if star_raw is not None:
            try:
                star = int(star_raw)
            except (ValueError, TypeError):
                pass

        rows = await fetch_hotels(area=area, star=star)

        if not rows:
            return ActionResult(slot_updates={
                "hotel_results": "抱歉，未找到符合条件的酒店。",
            })

        lines = []
        for r in rows:
            star_str = "★" * int(r.get("star_rating_code", 3))
            lines.append(f"{r.get('hotel_name', '')} {star_str} - {r.get('area_name', '')} - {r.get('address', '')}")
            if r.get("summary"):
                lines.append(f"  简介：{r['summary'][:100]}")
        return ActionResult(slot_updates={
            "hotel_results": "\n".join(lines),
        })
