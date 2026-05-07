"""知识检索处理器 - 统一调度知识检索"""

from __future__ import annotations

from .business import BusinessDataRetriever
from .faq import FAQRetriever


class KnowledgeHandler:
    """知识检索处理器

    根据意图分发到不同检索器，优先查 FAQ，再查业务数据。
    """

    def __init__(self) -> None:
        self._faq = FAQRetriever()
        self._business = BusinessDataRetriever()

    async def handle(self, intent: str, slots: dict) -> dict | None:
        """根据意图和槽位检索相关知识

        Args:
            intent: 意图类型（来自 IntentType 枚举值）
            slots: 已提取的槽位信息

        Returns:
            dict: {"type": "business"|"faq", "data": dict|list|str} 或 None
        """
        if intent == "product_query":
            return await self._handle_product_query(slots)
        elif intent == "order_query":
            return await self._handle_order_query(slots)
        elif intent == "trip_query":
            return await self._handle_trip_query(slots)
        else:
            # 对于其他意图（退款、投诉等），尝试 FAQ
            return await self._try_faq(intent, slots)

    async def _handle_product_query(self, slots: dict) -> dict | None:
        """处理产品咨询意图"""
        product_type = slots.get("product_type", "")
        area = slots.get("area", "")
        user_query = slots.get("user_message", "")

        # 先尝试 FAQ
        if user_query:
            faq_results = await self._faq.search(user_query, top_k=1)
            if faq_results:
                return {"type": "faq", "data": faq_results}

        # 根据产品类型查询业务数据
        if product_type in ("hotel", "酒店", "住宿"):
            star = slots.get("star")
            if star is not None:
                try:
                    star = int(star)
                except (ValueError, TypeError):
                    star = None
            data = await self._business.query_hotels(area=area, star=star)
            return {"type": "business", "data": data} if data else None

        elif product_type in ("scenic", "景区", "景点", "门票"):
            spot_type = slots.get("spot_type", "")
            data = await self._business.query_scenic_spots(
                area=area, spot_type=spot_type
            )
            return {"type": "business", "data": data} if data else None

        elif product_type in ("flight", "航班", "机票", "飞机"):
            departure = slots.get("departure", "")
            arrival = slots.get("arrival", "")
            date = slots.get("date", "")
            if departure and arrival:
                data = await self._business.query_flights(
                    departure=departure, arrival=arrival, date=date
                )
                return {"type": "business", "data": data} if data else None

        elif product_type in ("train", "火车", "火车票", "高铁"):
            departure = slots.get("departure", "")
            arrival = slots.get("arrival", "")
            date = slots.get("date", "")
            if departure and arrival:
                data = await self._business.query_trains(
                    departure=departure, arrival=arrival, date=date
                )
                return {"type": "business", "data": data} if data else None

        # 产品类型不明确，尝试通用搜索
        if user_query:
            faq_results = await self._faq.search(user_query, top_k=3)
            if faq_results:
                return {"type": "faq", "data": faq_results}

        return None

    async def _handle_order_query(self, slots: dict) -> dict | None:
        """处理订单查询意图"""
        order_no = slots.get("order_no", "")
        if not order_no:
            user_query = slots.get("user_message", "")
            if user_query:
                faq_results = await self._faq.search(user_query, top_k=2)
                if faq_results:
                    return {"type": "faq", "data": faq_results}
            return None

        data = await self._business.query_order(order_no)
        if data:
            return {"type": "business", "data": data}

        return None

    async def _handle_trip_query(self, slots: dict) -> dict | None:
        """处理出行信息查询意图"""
        order_no = slots.get("order_no", "")
        if not order_no:
            user_query = slots.get("user_message", "")
            if user_query:
                faq_results = await self._faq.search(user_query, top_k=2)
                if faq_results:
                    return {"type": "faq", "data": faq_results}
            return None

        data = await self._business.query_trip_info(order_no)
        if data:
            return {"type": "business", "data": data}

        return None

    async def _try_faq(self, intent: str, slots: dict) -> dict | None:
        """对非业务查询意图，尝试 FAQ 匹配。如果有 order_no，同时查订单。"""
        # 如果有 order_no，先查订单信息（退款/投诉场景通常需要订单上下文）
        order_no = slots.get("order_no", "")
        if order_no:
            order_data = await self._business.query_order(order_no)
            if order_data:
                return {"type": "business", "data": order_data}

        user_query = slots.get("user_message", "")
        if not user_query:
            parts = []
            for v in slots.values():
                if isinstance(v, str) and v:
                    parts.append(v)
            user_query = " ".join(parts)

        if user_query:
            faq_results = await self._faq.search(user_query, top_k=3)
            if faq_results:
                return {"type": "faq", "data": faq_results}

        return None
