from __future__ import annotations

from app.database import async_fetch_all, async_fetch_one, async_execute


class FAQRepository:
    """Database-backed FAQ entry storage and retrieval."""

    async def get_all(self) -> list[dict]:
        rows = await async_fetch_all(
            "SELECT id, category, question, answer, keywords, priority FROM faq_entries "
            "WHERE status_code = 'active' ORDER BY priority DESC"
        )
        return rows or []

    async def search_by_keyword(self, keyword: str) -> list[dict]:
        rows = await async_fetch_all(
            "SELECT id, category, question, answer, keywords, priority FROM faq_entries "
            "WHERE status_code = 'active' AND keywords LIKE %s ORDER BY priority DESC",
            (f"%{keyword}%",),
        )
        return rows or []

    async def add_entry(
        self, category: str, question: str, answer: str,
        keywords: str = "", priority: int = 0,
    ) -> None:
        await async_execute(
            """
            INSERT INTO faq_entries (category, question, answer, keywords, priority, status_code)
            VALUES (%s, %s, %s, %s, %s, 'active')
            """,
            (category, question, answer, keywords, priority),
        )
