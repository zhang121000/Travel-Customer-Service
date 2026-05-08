from __future__ import annotations

import asyncio
from typing import Any, Callable, Coroutine, TypeVar

T = TypeVar("T")


async def with_timeout(
    coro: Coroutine[Any, Any, T],
    timeout_s: float = 10.0,
    *,
    fallback: T | None = None,
    on_timeout: Callable[[], None] | None = None,
) -> T | None:
    """Run a coroutine with a timeout. Returns fallback on timeout."""
    try:
        return await asyncio.wait_for(coro, timeout=timeout_s)
    except asyncio.TimeoutError:
        if on_timeout:
            on_timeout()
        return fallback
    except Exception:
        return fallback
