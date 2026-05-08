from __future__ import annotations

import json
import uuid
from typing import Any

from app.database import async_execute, async_fetch_all, async_fetch_one

from ..utils import _now


class SessionService:
    """Manages conversation sessions and message persistence."""

    async def create_session(self, user_id: int, title: str = "") -> dict | None:
        now = _now()
        session_id = uuid.uuid4().hex[:16]
        display_title = title if title else "新会话"
        await async_execute(
            """
            INSERT INTO conversations (conversation_id, user_id, title, status_code, created_at, updated_at)
            VALUES (%s, %s, %s, 'active', %s, %s)
            """,
            (session_id, user_id, display_title, now, now),
        )
        return await self.get_session(session_id)

    async def ensure_session(self, session_id: str, user_id: int, first_message: str) -> None:
        title = first_message[:50] if len(first_message) <= 50 else first_message[:47] + "..."
        await async_execute(
            """
            INSERT IGNORE INTO conversations (conversation_id, user_id, title, status_code, created_at, updated_at)
            VALUES (%s, %s, %s, 'active', %s, %s)
            """,
            (session_id, user_id, title, _now(), _now()),
        )

    async def get_session(self, session_id: str) -> dict | None:
        return await async_fetch_one(
            """
            SELECT conversation_id, user_id, title, status_code, created_at, updated_at
            FROM conversations WHERE conversation_id = %s
            """,
            (session_id,),
        )

    async def delete_session(self, session_id: str, user_id: int) -> bool:
        session = await self.get_session(session_id)
        if session is None or session["user_id"] != user_id:
            return False
        await async_execute(
            "UPDATE conversations SET status_code = 'deleted', updated_at = %s WHERE conversation_id = %s",
            (_now(), session_id),
        )
        return True

    async def rename_session(self, session_id: str, user_id: int, title: str) -> dict | None:
        title = title.strip()
        if not title:
            return None
        session = await self.get_session(session_id)
        if session is None or session["user_id"] != user_id:
            return None
        now = _now()
        await async_execute(
            "UPDATE conversations SET title = %s, updated_at = %s WHERE conversation_id = %s",
            (title, now, session_id),
        )
        return await self.get_session(session_id)

    async def list_sessions(self, user_id: int, page_no: int, page_size: int) -> dict:
        offset = (page_no - 1) * page_size
        rows = await async_fetch_all(
            """
            SELECT conversation_id, user_id, title, status_code, created_at, updated_at
            FROM conversations
            WHERE user_id = %s AND status_code = 'active'
            ORDER BY updated_at DESC
            LIMIT %s OFFSET %s
            """,
            (user_id, page_size, offset),
        )
        total_row = await async_fetch_one(
            "SELECT COUNT(*) AS total FROM conversations WHERE user_id = %s AND status_code = 'active'",
            (user_id,),
        )
        return {
            "list": rows or [],
            "total": total_row["total"] if total_row else 0,
        }

    async def save_message(
        self,
        session_id: str,
        role: str,
        content: str,
        metadata: dict | None = None,
    ) -> None:
        now = _now()
        meta_json = json.dumps(metadata, ensure_ascii=False) if metadata else None
        await async_execute(
            """
            INSERT INTO messages (conversation_id, role, content, metadata, created_at)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (session_id, role, content, meta_json, now),
        )
        await async_execute(
            "UPDATE conversations SET updated_at = %s WHERE conversation_id = %s",
            (now, session_id),
        )

    async def list_messages(self, session_id: str, page_no: int, page_size: int) -> dict:
        offset = (page_no - 1) * page_size
        rows = await async_fetch_all(
            """
            SELECT id, conversation_id, role, content, metadata, created_at
            FROM messages
            WHERE conversation_id = %s
            ORDER BY created_at ASC
            LIMIT %s OFFSET %s
            """,
            (session_id, page_size, offset),
        )
        total_row = await async_fetch_one(
            "SELECT COUNT(*) AS total FROM messages WHERE conversation_id = %s",
            (session_id,),
        )
        result = []
        for row in (rows or []):
            meta = row.get("metadata")
            if isinstance(meta, str):
                try:
                    meta = json.loads(meta)
                except json.JSONDecodeError:
                    meta = None
            row["metadata"] = meta
            result.append(row)
        return {
            "list": result,
            "total": total_row["total"] if total_row else 0,
        }
