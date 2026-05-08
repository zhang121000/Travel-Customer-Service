from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from ..llm.client import ChatMessage, get_llm_client
from ..task.actions.custom.shared import (
    fetch_order, fetch_hotels, fetch_scenic_spots, fetch_flights, fetch_trains,
)
from ..knowledge.faq import FAQRetriever

if TYPE_CHECKING:
    from .context_builder import KnowledgeContext

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class KnowledgeChunk:
    content: str


class KnowledgeProvider:
    provider_id = ""

    async def retrieve(self, query: str, context: "KnowledgeContext") -> list[KnowledgeChunk]:
        return []


class KnowledgeProviderRegistry:
    def __init__(self, providers: list[KnowledgeProvider]) -> None:
        self._providers_by_id = {p.provider_id: p for p in providers if p.provider_id}

    def get(self, provider_id: str) -> KnowledgeProvider | None:
        return self._providers_by_id.get(provider_id)


class OrderDBProvider(KnowledgeProvider):
    provider_id = "db.order"

    async def retrieve(self, query: str, context: "KnowledgeContext") -> list[KnowledgeChunk]:
        order_no = context.order_no or context.user_message
        if not order_no:
            return []
        payload = await fetch_order(order_no)
        if payload is None:
            return [KnowledgeChunk(content=f"订单号：{order_no}\n当前系统中没有查到订单信息。")]
        status = payload.get("status_code", "未知")
        amount = payload.get("payable_amount", "未知")
        items = payload.get("items", [])
        parts = [f"订单号：{order_no}", f"订单状态：{status}", f"订单金额：¥{amount}"]
        if items:
            titles = [i.get("product_name", "") for i in items if i.get("product_name")]
            if titles:
                parts.append("订单商品：" + "、".join(titles[:5]))
        return [KnowledgeChunk(content="\n".join(parts))]


class HotelDBProvider(KnowledgeProvider):
    provider_id = "db.hotel"

    async def retrieve(self, query: str, context: "KnowledgeContext") -> list[KnowledgeChunk]:
        parsed = await _parse_area_query(query)
        area = (parsed or {}).get("area", "")
        name = (parsed or {}).get("name", "")
        rows = await fetch_hotels(area=area, name=name)
        if not rows:
            return [KnowledgeChunk(content="抱歉，未找到符合条件的酒店信息。")]
        lines = [f"{r.get('hotel_name', '')} ★{r.get('star_rating_code', '')} - {r.get('area_name', '')}" for r in rows[:10]]
        return [KnowledgeChunk(content="\n".join(lines))]


class ScenicDBProvider(KnowledgeProvider):
    provider_id = "db.scenic"

    async def retrieve(self, query: str, context: "KnowledgeContext") -> list[KnowledgeChunk]:
        parsed = await _parse_area_query(query)
        area = (parsed or {}).get("area", "")
        name = (parsed or {}).get("name", "")
        rows = await fetch_scenic_spots(area=area, name=name)
        if not rows:
            return [KnowledgeChunk(content="抱歉，未找到符合条件的景区信息。")]
        lines = [f"{r.get('scenic_name', '')} ({r.get('rating_code', '')}) - {r.get('area_name', '')}" for r in rows[:10]]
        return [KnowledgeChunk(content="\n".join(lines))]


class FlightDBProvider(KnowledgeProvider):
    provider_id = "db.flight"

    async def retrieve(self, query: str, context: "KnowledgeContext") -> list[KnowledgeChunk]:
        params = await _parse_transport_query(query)
        if params is None:
            return [KnowledgeChunk(content="航班查询请提供出发地和目的地，例如：从北京到上海的航班。")]
        rows = await fetch_flights(
            departure=params["departure"],
            arrival=params["arrival"],
            date=params.get("date", ""),
        )
        if not rows:
            dep = params["departure"]
            arr = params["arrival"]
            return [KnowledgeChunk(content=f"抱歉，未找到从{dep}到{arr}的航班信息。")]
        lines = []
        for r in rows[:10]:
            dep_time = r.get("departure_time", "")
            arr_time = r.get("arrival_time", "")
            price = r.get("sale_price_amount", "")
            cabin = r.get("cabin_class_code", "")
            lines.append(
                f"{r.get('flight_no', '')} {r.get('departure_city', '')}→{r.get('arrival_city', '')} "
                f"{dep_time}-{arr_time} {cabin}舱 ¥{price}"
            )
        return [KnowledgeChunk(content="【航班】\n" + "\n".join(lines))]


class TrainDBProvider(KnowledgeProvider):
    provider_id = "db.train"

    async def retrieve(self, query: str, context: "KnowledgeContext") -> list[KnowledgeChunk]:
        params = await _parse_transport_query(query)
        if params is None:
            return [KnowledgeChunk(content="火车票查询请提供出发地和目的地，例如：从北京到上海的高铁。")]
        rows = await fetch_trains(
            departure=params["departure"],
            arrival=params["arrival"],
            date=params.get("date", ""),
        )
        if not rows:
            dep = params["departure"]
            arr = params["arrival"]
            return [KnowledgeChunk(content=f"抱歉，未找到从{dep}到{arr}的火车票信息。")]
        lines = []
        for r in rows[:10]:
            dep_time = r.get("departure_time", "")
            arr_time = r.get("arrival_time", "")
            price = r.get("sale_price_amount", "")
            seat = r.get("seat_class_code", "")
            lines.append(
                f"{r.get('train_no', '')} {r.get('departure_city', '')}→{r.get('arrival_city', '')} "
                f"{dep_time}-{arr_time} {seat}座 ¥{price}"
            )
        return [KnowledgeChunk(content="【火车】\n" + "\n".join(lines))]


class FAQKnowledgeProvider(KnowledgeProvider):
    provider_id = "faq.default"

    def __init__(self) -> None:
        self._faq = FAQRetriever()

    async def retrieve(self, query: str, context: "KnowledgeContext") -> list[KnowledgeChunk]:
        results = await self._faq.search(query, top_k=3)
        if not results:
            return []
        return [KnowledgeChunk(content=f"问：{r['question']}\n答：{r['answer']}") for r in results]


# --- Area query parsing (hotel / scenic) ---

_AREA_RE = re.compile(
    r"(?:介绍[一下]?|了解)(?P<name>[一-龥]{2,20})"
    r"|推荐(?P<rec_name>[一-龥]{2,20}?)(?:的|附近|有什么|有没有)(?:酒店|住宿|旅馆|景区|景点|好玩)?"
    r"|说说(?P<say_name>[一-龥]{2,20})"
    r"|在(?P<area_in>[一-龥]{2,6})(?:的|附近|有|哪里|有什么)"
    r"|(?P<area_pref>[一-龥]{2,6})(?:的|附近|地区)(?:酒店|住宿|旅馆|景区|景点|好玩)"
    r"|(?P<area_suf>[一-龥]{2,6})(?:有什么|有没有|有哪些)(?:酒店|住宿|旅馆|景区|景点|好玩)",
)


async def _parse_area_query(query: str) -> dict | None:
    """Extract area and optional entity name from a free-text hotel/scenic query."""
    m = _AREA_RE.search(query)
    if m:
        name = m.group("name")
        if name:
            # "介绍下西宁新华联索菲特大酒店"
            area = name[:2] if len(name) >= 4 else ""
            return {"area": area, "name": name}
        name = m.group("rec_name")
        if name:
            # "推荐北京的住宿" → area="北京" not name
            return {"area": name[:2], "name": ""}
        name = m.group("say_name")
        if name:
            # "说说杭州西湖的景色" → try to extract area + name
            area = name[:2] if len(name) >= 4 else ""
            return {"area": area, "name": name}
        area = m.group("area_in") or m.group("area_pref") or m.group("area_suf") or ""
        return {"area": area, "name": ""}

    # LLM fallback for ambiguous queries
    try:
        from ..llm.client import ChatMessage, get_llm_client

        client = get_llm_client()
        response = await client.chat_completion(
            messages=[
                ChatMessage(
                    role="system",
                    content=(
                        "从用户查询中提取地点和关键词。"
                        "以JSON格式返回: {\"area\": \"城市或区域名\", \"name\": \"酒店或景区名称(没有则为空字符串)\"}。"
                        "如果无法提取地点，返回{\"area\": \"\"}。"
                    ),
                ),
                ChatMessage(role="user", content=query),
            ],
            temperature=0,
            response_format={"type": "json_object"},
        )
        data = json.loads(response.content)
        return {"area": data.get("area", ""), "name": data.get("name", "")}
    except Exception:
        logger.debug("LLM area query parsing failed", exc_info=True)
        return None


# --- Transport query parsing ---

_ROUTE_RE = re.compile(
    r"(?:从|由|自)(?P<departure>[一-龥]{2,10})(?:到|去|至|飞|前往)(?P<arrival>[一-龥]{2,10}?)(?:(?:怎么|如何|什么|的|吗|呢|吧|啊|有|要)[一-龥]{0,5}|[，。？、！\s]|$)",
)


async def _parse_transport_query(query: str) -> dict | None:
    """Extract departure, arrival, and optional date from a free-text transport query."""
    m = _ROUTE_RE.search(query)
    if m:
        return {
            "departure": m.group("departure"),
            "arrival": m.group("arrival"),
            "date": "",
        }
    if "到" in query or "去" in query:
        return await _parse_transport_query_with_llm(query)
    return None


async def _parse_transport_query_with_llm(query: str) -> dict | None:
    """Fall back to LLM parsing for ambiguous transport queries."""
    try:
        client = get_llm_client()
        response = await client.chat_completion(
            messages=[
                ChatMessage(
                    role="system",
                    content=(
                        "从用户查询中提取出发地、目的地和日期。"
                        "以JSON格式返回: {\"departure\": \"城市名\", \"arrival\": \"城市名\", \"date\": \"YYYY-MM-DD或空\"}。"
                        "如果无法提取，返回{\"departure\": null}。"
                    ),
                ),
                ChatMessage(role="user", content=query),
            ],
            temperature=0,
            response_format={"type": "json_object"},
        )
        data = json.loads(response.content)
        if data.get("departure") and data.get("arrival"):
            return {
                "departure": data["departure"],
                "arrival": data["arrival"],
                "date": data.get("date", ""),
            }
        return None
    except Exception:
        logger.debug("LLM transport query parsing failed", exc_info=True)
        return None
