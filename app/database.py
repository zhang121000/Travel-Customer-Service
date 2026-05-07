import asyncio
from contextlib import contextmanager
from typing import Any, Iterable, cast

import pymysql
from pymysql.cursors import DictCursor

from .config import DB_CONFIG


def get_connection() -> pymysql.connections.Connection:
    return pymysql.connect(**DB_CONFIG)


@contextmanager
def db_cursor(dict_cursor: bool = True):
    conn = get_connection()
    cursor = conn.cursor(DictCursor if dict_cursor else None)
    try:
        yield conn, cursor
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


def fetch_one(sql: str, params: Any | None = None) -> dict[str, Any] | None:
    with db_cursor() as (_, cursor):
        cursor.execute(sql, params)
        return cast(dict[str, Any] | None, cursor.fetchone())


def fetch_all(sql: str, params: Any | None = None) -> list[dict[str, Any]]:
    with db_cursor() as (_, cursor):
        cursor.execute(sql, params)
        return cast(list[dict[str, Any]], list(cursor.fetchall()))


def execute(sql: str, params: Any | None = None) -> int:
    with db_cursor() as (_, cursor):
        affected = cursor.execute(sql, params)
        return 0 if affected is None else int(affected)


def executemany(sql: str, params: Iterable[tuple[Any, ...]]) -> int:
    with db_cursor() as (_, cursor):
        affected = cursor.executemany(sql, params)
        return 0 if affected is None else int(affected)


# ---- async wrappers (for use in async FastAPI handlers) ----

async def async_fetch_one(sql: str, params: Any | None = None) -> dict[str, Any] | None:
    return await asyncio.to_thread(fetch_one, sql, params)


async def async_fetch_all(sql: str, params: Any | None = None) -> list[dict[str, Any]]:
    return await asyncio.to_thread(fetch_all, sql, params)


async def async_execute(sql: str, params: Any | None = None) -> int:
    return await asyncio.to_thread(execute, sql, params)


async def async_executemany(sql: str, params: Iterable[tuple[Any, ...]]) -> int:
    return await asyncio.to_thread(executemany, sql, params)
