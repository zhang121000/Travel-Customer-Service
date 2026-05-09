import asyncio
import logging
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from .config import APP_PORT
from .routers.auth import router as auth_router
from .routers.marketing import router as marketing_router
from .routers.orders import router as orders_router
from .routers.products import router as products_router
from .routers.refunds import router as refunds_router
from .routers.users import router as users_router

logger = logging.getLogger(__name__)

OPENAPI_TAGS = [
    {"name": "auth", "description": "0. 认证与注册"},
    {"name": "users", "description": "1. 用户中心与会员信息"},
    {"name": "products", "description": "2. 商品搜索、详情与价格查询"},
    {"name": "marketing", "description": "3. 营销与优惠券"},
    {"name": "orders", "description": "4. 交易、订单与支付"},
    {"name": "refunds", "description": "5. 售后与退款"},
]

app = FastAPI(title="Travel Data API", version="0.1.0", openapi_tags=OPENAPI_TAGS)

limiter = Limiter(key_func=get_remote_address, default_limits=["200/minute"])
app.state.limiter = limiter


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request, exc):
    return JSONResponse(status_code=429, content={"detail": "请求过于频繁，请稍后再试"})


_cors_raw = os.environ.get("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000")
_cors_origins = [o.strip() for o in _cors_raw.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(products_router)
app.include_router(marketing_router)
app.include_router(orders_router)
app.include_router(refunds_router)


@app.on_event("startup")
async def _start_cleanup_task():
    from .routers.orders import close_expired_pending_orders

    async def _cleanup_loop():
        while True:
            await asyncio.sleep(600)  # every 10 minutes
            try:
                result = await asyncio.to_thread(close_expired_pending_orders)
                if result.get("closed", 0) > 0:
                    logger.info("Expired pending orders cleaned up: %s", result)
            except Exception:
                logger.exception("Failed to clean up expired pending orders")

    asyncio.create_task(_cleanup_loop())


@app.exception_handler(ValueError)
async def handle_value_error(_, exc: ValueError):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=APP_PORT, reload=False)
