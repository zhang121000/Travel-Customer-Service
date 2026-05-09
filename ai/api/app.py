import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from ..db_init import ensure_tables
from ..infrastructure.database import init_db_engine, close_db_engine
from ..llm.client import get_llm_client
from .routers.chat_router import router as chat_router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_tables()
    init_db_engine()
    logger.info("AI service started with flow engine")
    yield
    await get_llm_client().close()
    await close_db_engine()
    logger.info("AI service shut down")


app = FastAPI(title="Travel AI Customer Service", version="0.2.0", lifespan=lifespan)


_cors_raw = os.environ.get("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000")
_cors_origins = [o.strip() for o in _cors_raw.split(",") if o.strip()]


class APIKeyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.url.path in ("/health", "/docs", "/openapi.json", "/debug/schema"):
            return await call_next(request)
        api_key = os.environ.get("AI_API_KEY", "")
        if not api_key:
            return await call_next(request)
        provided = request.headers.get("X-API-Key", "")
        if provided != api_key:
            return JSONResponse(
                status_code=401,
                content={"detail": "Invalid or missing API key"},
            )
        return await call_next(request)


class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.url.path in ("/health", "/docs", "/openapi.json", "/debug/schema"):
            return await call_next(request)
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return JSONResponse(
                status_code=401,
                content={"detail": "缺少认证凭据"},
            )
        from app.auth import decode_access_token
        try:
            user_id = decode_access_token(auth_header[7:])
            request.state.user_id = user_id
        except Exception:
            return JSONResponse(
                status_code=401,
                content={"detail": "无效的认证凭据"},
            )
        return await call_next(request)


app.include_router(chat_router)

# Auth middlewares run first (innermost), then CORS wraps the response outermost
app.add_middleware(APIKeyMiddleware)
app.add_middleware(AuthMiddleware)
# CORSMiddleware must be outermost so all error responses get CORS headers
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-API-Key"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}

@app.get("/debug/schema")
def debug_schema():
    from .schemas import ChatRequest
    import json
    return json.loads(ChatRequest.model_json_schema())
