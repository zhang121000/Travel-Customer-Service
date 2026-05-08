import asyncio

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession, create_async_engine, AsyncEngine

from ..conf.config import get_config

cfg = get_config()

_database_url = f"mysql+aiomysql://{cfg.db.user}:{cfg.db.password}@{cfg.db.host}:{cfg.db.port}/{cfg.db.database}"

engine: AsyncEngine | None = None
session_factory: async_sessionmaker[AsyncSession] | None = None


def init_db_engine() -> None:
    global engine, session_factory
    engine = create_async_engine(_database_url, echo=False, pool_pre_ping=True)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)


async def close_db_engine():
    if engine is not None:
        await engine.dispose()
