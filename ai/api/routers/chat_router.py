from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Query
from fastapi.responses import StreamingResponse

from ...engine.dialogue_engine import get_dialogue_engine
from ..schemas import (
    ChatRequest,
    ChatResponse,
    MessageListResponse,
    MessageModel,
    SessionListResponse,
    SessionModel,
    StreamChunk,
)

router = APIRouter(prefix="/api/v1", tags=["chat"])


def _format_datetime(dt: Any) -> str:
    if dt is None:
        return ""
    return str(dt)


@router.post("/chat", response_model=ChatResponse)
async def chat(body: ChatRequest):
    engine = get_dialogue_engine()
    sid = body.sessionId
    session_id = uuid.uuid4().hex[:16] if not sid or sid in ("null", "string", "undefined") else sid
    result = await engine.handle_message(
        session_id=session_id,
        user_id=body.userId,
        message=body.message,
    )
    return ChatResponse(
        sessionId=session_id,
        message=result["response"],
        intent=result.get("intent"),
        slots=result.get("slots"),
    )


@router.post("/chat/stream")
async def chat_stream(body: ChatRequest):
    engine = get_dialogue_engine()
    sid = body.sessionId
    session_id = uuid.uuid4().hex[:16] if not sid or sid in ("null", "string", "undefined") else sid

    async def generate():
        async for chunk in engine.handle_message_stream(
            session_id=session_id,
            user_id=body.userId,
            message=body.message,
        ):
            import json
            data = StreamChunk(sessionId=session_id, content=chunk, done=False)
            yield f"data: {data.model_dump_json()}\n\n"
        done = StreamChunk(sessionId=session_id, content="", done=True)
        yield f"data: {done.model_dump_json()}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")


@router.get("/sessions", response_model=SessionListResponse)
async def list_sessions(
    user_id: Annotated[int, Query(alias="userId", description="用户ID")],
    page_no: Annotated[int, Query(alias="pageNo", description="页码")] = 1,
    page_size: Annotated[int, Query(alias="pageSize", description="每页数量")] = 20,
):
    engine = get_dialogue_engine()
    result = await engine.list_sessions(user_id, page_no, page_size)
    return SessionListResponse(
        list=[
            SessionModel(
                sessionId=s["conversation_id"],
                userId=s["user_id"],
                title=s.get("title"),
                statusCode=s.get("status_code", "active"),
                createdAt=_format_datetime(s.get("created_at")),
                updatedAt=_format_datetime(s.get("updated_at")),
            )
            for s in result["list"]
        ],
        total=result["total"],
    )


@router.get("/sessions/{sessionId}", response_model=SessionModel)
async def get_session(
    session_id: Annotated[str, Path(alias="sessionId", description="会话ID")],
    user_id: Annotated[int, Query(alias="userId", description="用户ID")],
):
    from fastapi import HTTPException

    engine = get_dialogue_engine()
    session = await engine.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    if session["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="无权访问该会话")
    return SessionModel(
        sessionId=session["conversation_id"],
        userId=session["user_id"],
        title=session.get("title"),
        statusCode=session.get("status_code", "active"),
        createdAt=_format_datetime(session.get("created_at")),
        updatedAt=_format_datetime(session.get("updated_at")),
    )


@router.get("/sessions/{sessionId}/messages", response_model=MessageListResponse)
async def list_messages(
    session_id: Annotated[str, Path(alias="sessionId", description="会话ID")],
    user_id: Annotated[int, Query(alias="userId", description="用户ID")],
    page_no: Annotated[int, Query(alias="pageNo", description="页码")] = 1,
    page_size: Annotated[int, Query(alias="pageSize", description="每页数量")] = 50,
):
    from fastapi import HTTPException

    engine = get_dialogue_engine()
    session = await engine.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    if session["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="无权访问该会话")
    result = await engine.list_messages(session_id, page_no, page_size)
    return MessageListResponse(
        list=[
            MessageModel(
                id=m["id"],
                conversationId=m["conversation_id"],
                role=m["role"],
                content=m["content"],
                metadata=m.get("metadata"),
                createdAt=_format_datetime(m.get("created_at")),
            )
            for m in result["list"]
        ],
        total=result["total"],
    )
