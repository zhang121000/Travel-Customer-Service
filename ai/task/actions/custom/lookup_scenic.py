from ..base import Action, ActionResult
from .shared import fetch_scenic_spots
from ....domain.state import DialogueState


class LookupScenicAction(Action):
    name = "action_lookup_scenic"

    async def run(self, state: DialogueState, **kwargs: object) -> ActionResult:
        area = str(state.get_slot("area") or "").strip()
        spot_type = str(state.get_slot("spot_type") or "").strip()

        rows = await fetch_scenic_spots(area=area, spot_type=spot_type)

        if not rows:
            return ActionResult(slot_updates={
                "scenic_results": "抱歉，未找到符合条件的景区。",
            })

        lines = []
        for r in rows:
            rating = r.get("rating_code", "")
            lines.append(f"{r.get('scenic_name', '')} ({rating}) - {r.get('area_name', '')} - {r.get('address', '')}")
            if r.get("summary"):
                lines.append(f"  简介：{r['summary'][:100]}")
        return ActionResult(slot_updates={
            "scenic_results": "\n".join(lines),
        })
