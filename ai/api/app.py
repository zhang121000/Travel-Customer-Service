import logging
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from ..db_init import ensure_tables
from .routers.chat_router import router as chat_router

logger = logging.getLogger(__name__)

app = FastAPI(title="Travel AI Customer Service", version="0.1.0")


@app.on_event("startup")
def on_startup():
    ensure_tables()


# ---- CORS (从环境变量读取允许的源) ----
_cors_raw = os.environ.get("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000")
_cors_origins = [o.strip() for o in _cors_raw.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---- API Key 认证中间件 ----
class APIKeyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # 健康检查免认证
        if request.url.path == "/health":
            return await call_next(request)
        api_key = os.environ.get("AI_API_KEY", "")
        if not api_key:
            # 未配置 key = 跳过认证（开发模式）
            return await call_next(request)
        provided = request.headers.get("X-API-Key", "")
        if provided != api_key:
            return JSONResponse(
                status_code=401,
                content={"detail": "Invalid or missing API key"},
            )
        return await call_next(request)


app.add_middleware(APIKeyMiddleware)

app.include_router(chat_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
