"""FAQ retrieval — policy, booking rules, travel tips."""

from __future__ import annotations

import json

from ..llm.client import ChatMessage, get_llm_client
from ..repository.faq_repository import FAQRepository

# Keyword → FAQ question mapping for fast lookup
_SYNONYM_MAP: dict[str, list[str]] = {
    "退款": ["退款政策", "退票手续费"],
    "退票": ["退改规则", "退票手续费"],
    "取消": ["退改规则", "退款政策"],
    "改签": ["改签规则", "退改规则"],
    "保险": ["旅游保险"],
    "行李": ["行李规定"],
    "签证": ["签证信息"],
    "儿童": ["儿童票"],
    "小孩": ["儿童票"],
    "孩子": ["儿童票"],
    "入住": ["酒店入住"],
    "退房": ["酒店入住"],
    "积分": ["会员积分"],
    "发票": ["发票开具"],
    "开发票": ["发票开具"],
    "优惠": ["优惠券使用"],
    "优惠券": ["优惠券使用"],
    "折扣": ["优惠券使用"],
    "客服": ["客服电话"],
    "人工": ["客服电话"],
    "支付": ["支付方式"],
    "付款": ["支付方式"],
    "预订": ["预订规则"],
    "下单": ["预订规则"],
}


class FAQRetriever:
    """FAQ retriever — keyword matching + LLM fuzzy matching, DB-backed."""

    def __init__(self) -> None:
        self._repo = FAQRepository()
        self._cache: list[dict] | None = None

    async def _get_entries(self) -> list[dict]:
        if self._cache is None:
            self._cache = await self._repo.get_all()
        return self._cache

    def invalidate_cache(self) -> None:
        self._cache = None

    async def search(self, query: str, top_k: int = 3) -> list[dict[str, str]]:
        """Search FAQ, return most relevant entries."""
        entries = await self._get_entries()
        if not entries:
            return []

        # Build question→answer map
        faq_map: dict[str, str] = {e["question"]: e["answer"] for e in entries}

        # Round 1: exact keyword match in question
        matched: set[str] = set()
        for entry in entries:
            question = entry["question"]
            if question in query:
                matched.add(question)

        # Round 2: synonym/keyword match
        for keyword, titles in _SYNONYM_MAP.items():
            if keyword in query:
                for t in titles:
                    if t in faq_map:
                        matched.add(t)

        if matched:
            results = []
            for title in list(matched)[:top_k]:
                results.append({"question": title, "answer": faq_map[title]})
            return results

        # Round 3: DB keyword column LIKE match
        for entry in entries:
            kw = entry.get("keywords", "")
            if kw:
                for k in kw.split(","):
                    if k.strip() and k.strip() in query:
                        matched.add(entry["question"])
        if matched:
            results = []
            for title in list(matched)[:top_k]:
                results.append({"question": title, "answer": faq_map[title]})
            return results

        # Round 4: LLM fuzzy match
        return await self._llm_match(query, faq_map, top_k)

    async def _llm_match(
        self, query: str, faq_map: dict[str, str], top_k: int,
    ) -> list[dict[str, str]]:
        faq_list = "\n".join(
            f"- {title}: {answer[:60]}..."
            for title, answer in faq_map.items()
        )

        prompt = f"""以下是我们的FAQ列表：
{faq_list}

用户问题: {query}

请判断用户问题与哪些FAQ最相关。
返回格式为JSON对象，包含 "results" 字段，值为数组，每个元素包含 "question"(FAQ标题) 和 "relevance"(0-1的相关度)。
最多返回{top_k}条，如果没有相关的返回空数组。
只返回JSON，不要其他文字。"""

        client = get_llm_client()
        try:
            resp = await client.chat_completion(
                messages=[
                    ChatMessage(role="system", content="你是一个FAQ匹配助手，负责判断用户问题与FAQ条目的相关性。"),
                    ChatMessage(role="user", content=prompt),
                ],
                temperature=0.1,
                max_tokens=512,
                response_format={"type": "json_object"},
            )
            parsed = json.loads(resp.content)
            items = parsed.get("results", parsed.get("items", []))
            if not isinstance(items, list):
                return []

            results = []
            for item in items[:top_k]:
                question = item.get("question", "")
                if question in faq_map:
                    results.append({"question": question, "answer": faq_map[question]})
            return results
        except Exception:
            return []

    async def search_one(self, query: str) -> str | None:
        results = await self.search(query, top_k=1)
        if results:
            return results[0]["answer"]
        return None
