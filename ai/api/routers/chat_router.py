from __future__ import annotations

import logging
import re
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Path, Query
from fastapi.responses import StreamingResponse
from starlette.requests import Request

from ..schemas import (
    ChatRequest,
    ChatResponse,
    MessageListResponse,
    MessageModel,
    RenameSessionRequest,
    SessionListResponse,
    SessionModel,
    StreamChunk,
)
from ...domain.message import Message, MessageType
from ...engine.dialogue_engine_builder import build_dialogue_engine
from ...repository.dialogue_repository import DialogueStateRepository
from ...service.session_service import SessionService
from ...infrastructure import database as _db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["chat"])

# Splits after Chinese/English sentence-ending punctuation or newlines
_SPLIT_RE = re.compile(r"(?<=[。！？\n.!?])")

_engine = None
_session_service: SessionService | None = None


def _get_engine():
    global _engine
    if _engine is None:
        _engine = build_dialogue_engine()
    return _engine


def _get_session_service() -> SessionService:
    global _session_service
    if _session_service is None:
        _session_service = SessionService()
    return _session_service


def _sanitize_session_id(sid: str | None) -> str:
    if not sid or sid in ("null", "string", "undefined"):
        return uuid.uuid4().hex[:16]
    return sid


def _format_datetime(dt: Any) -> str:
    if dt is None:
        return ""
    return str(dt)


def _split_for_streaming(text: str) -> list[str]:
    if not text:
        return []
    parts = _SPLIT_RE.split(text)
    return [p for p in parts if p]


async def _load_dialogue_state(sender_id: str):
    if _db.session_factory is None:
        from ...domain.state import DialogueState
        return DialogueState(sender_id=sender_id)
    async with _db.session_factory() as session:
        repo = DialogueStateRepository(session)
        return await repo.load(sender_id)


async def _save_dialogue_state(state) -> None:
    if _db.session_factory is None:
        return
    async with _db.session_factory() as session:
        repo = DialogueStateRepository(session)
        await repo.save(state)


@router.post("/chat", response_model=ChatResponse)
async def chat(body: ChatRequest, request: Request):
    user_id = getattr(request.state, 'user_id', body.userId)
    session_id = _sanitize_session_id(body.sessionId)
    svc = _get_session_service()
    engine = _get_engine()

    await svc.ensure_session(session_id, user_id, body.message)
    await svc.save_message(session_id, "user", body.message)

    sender_id = str(user_id)
    msg = Message(
        message_id=str(uuid.uuid4()),
        sender_id=sender_id,
        type=MessageType.TEXT,
        text=body.message,
    )

    try:
        state = await _load_dialogue_state(sender_id)
        result = await engine.process(msg, state)
        await _save_dialogue_state(state)

        response_text = ""
        if result.messages:
            response_text = "\n".join(m.text for m in result.messages if m.text)

        intent = state.latest_action_name or ""
        slots = state.visible_slots()

        await svc.save_message(session_id, "assistant", response_text, {
            "intent": intent,
            "slots": slots,
        })

        return ChatResponse(
            sessionId=session_id,
            message=response_text,
            intent=intent if intent else None,
            slots=slots if slots else None,
        )
    except Exception:
        logger.exception("Chat error: session=%s user=%s", session_id, user_id)
        error_text = "抱歉，系统处理遇到问题，请稍后重试。"
        try:
            await svc.save_message(session_id, "assistant", error_text)
        except Exception:
            pass
        return ChatResponse(
            sessionId=session_id,
            message=error_text,
            intent=None,
            slots=None,
        )


@router.post("/chat/stream")
async def chat_stream(body: ChatRequest, request: Request):
    user_id = getattr(request.state, 'user_id', body.userId)
    session_id = _sanitize_session_id(body.sessionId)
    svc = _get_session_service()
    engine = _get_engine()

    await svc.ensure_session(session_id, user_id, body.message)
    await svc.save_message(session_id, "user", body.message)

    sender_id = str(user_id)
    msg = Message(
        message_id=str(uuid.uuid4()),
        sender_id=sender_id,
        type=MessageType.TEXT,
        text=body.message,
    )

    async def generate():
        try:
            state = await _load_dialogue_state(sender_id)
            result = await engine.process(msg, state)
            await _save_dialogue_state(state)

            response_text = ""
            if result.messages:
                response_text = "\n".join(m.text for m in result.messages if m.text)

            intent = state.latest_action_name or ""
            slots = state.visible_slots()

            await svc.save_message(session_id, "assistant", response_text, {
                "intent": intent,
                "slots": slots,
            })

            for chunk in _split_for_streaming(response_text):
                data = StreamChunk(sessionId=session_id, content=chunk, done=False)
                yield f"data: {data.model_dump_json()}\n\n"
            done = StreamChunk(sessionId=session_id, content="", done=True)
            yield f"data: {done.model_dump_json()}\n\n"
        except Exception:
            logger.exception("SSE stream error: session_id=%s", session_id)
            err = StreamChunk(
                sessionId=session_id,
                content="抱歉，系统处理遇到问题，请稍后重试。",
                done=True,
            )
            yield f"data: {err.model_dump_json()}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")


@router.get("/sessions", response_model=SessionListResponse)
async def list_sessions(
    request: Request,
    page_no: Annotated[int, Query(alias="pageNo", description="页码")] = 1,
    page_size: Annotated[int, Query(alias="pageSize", description="每页数量")] = 20,
):
    user_id = request.state.user_id
    svc = _get_session_service()
    result = await svc.list_sessions(user_id, page_no, page_size)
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
    request: Request,
):
    user_id = request.state.user_id
    svc = _get_session_service()
    session = await svc.get_session(session_id)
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


@router.post("/sessions", response_model=SessionModel, status_code=201)
async def create_session(
    request: Request,
    title: Annotated[str | None, Query(description="会话标题")] = None,
):
    user_id = request.state.user_id
    svc = _get_session_service()
    session = await svc.create_session(user_id, title or "")
    if session is None:
        raise HTTPException(status_code=500, detail="创建会话失败")
    return SessionModel(
        sessionId=session["conversation_id"],
        userId=session["user_id"],
        title=session.get("title"),
        statusCode=session.get("status_code", "active"),
        createdAt=_format_datetime(session.get("created_at")),
        updatedAt=_format_datetime(session.get("updated_at")),
    )


@router.delete("/sessions/{sessionId}", status_code=204)
async def delete_session(
    session_id: Annotated[str, Path(alias="sessionId", description="会话ID")],
    request: Request,
):
    user_id = request.state.user_id
    svc = _get_session_service()
    session = await svc.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    if session["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="无权访问该会话")
    await svc.delete_session(session_id, user_id)


@router.patch("/sessions/{sessionId}", response_model=SessionModel)
async def rename_session(
    session_id: Annotated[str, Path(alias="sessionId", description="会话ID")],
    request: Request,
    body: RenameSessionRequest,
):
    user_id = request.state.user_id
    svc = _get_session_service()
    session = await svc.rename_session(session_id, user_id, body.title)
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在或无权操作")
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
    request: Request,
    page_no: Annotated[int, Query(alias="pageNo", description="页码")] = 1,
    page_size: Annotated[int, Query(alias="pageSize", description="每页数量")] = 50,
):
    user_id = request.state.user_id
    svc = _get_session_service()
    session = await svc.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    if session["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="无权访问该会话")
    result = await svc.list_messages(session_id, page_no, page_size)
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
