from __future__ import annotations

import contextvars
import functools
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from loguru import logger


@dataclass(slots=True)
class TraceStep:
    name: str
    duration_ms: float = 0.0
    status: str = "ok"
    metadata: dict[str, Any] = field(default_factory=dict)


_trace_steps: contextvars.ContextVar[list[TraceStep]] = contextvars.ContextVar(
    "trace_steps", default=[]
)


def get_trace_steps() -> list[TraceStep]:
    return _trace_steps.get()


def clear_trace() -> None:
    _trace_steps.set([])


def add_trace_step(step: TraceStep) -> None:
    steps = _trace_steps.get()
    steps.append(step)
    _trace_steps.set(steps)


def traced(name: str | None = None):
    """Decorator: log entry/exit/duration for async functions."""
    def decorator(func: Callable):
        label = name or func.__name__

        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            started = time.perf_counter()
            try:
                result = await func(*args, **kwargs)
                duration = (time.perf_counter() - started) * 1000
                step = TraceStep(name=label, duration_ms=round(duration, 2), status="ok")
                add_trace_step(step)
                logger.debug("[trace] {} took {:.1f}ms", label, duration)
                return result
            except Exception as exc:
                duration = (time.perf_counter() - started) * 1000
                step = TraceStep(
                    name=label,
                    duration_ms=round(duration, 2),
                    status="error",
                    metadata={"error": str(exc)},
                )
                add_trace_step(step)
                logger.warning("[trace] {} failed after {:.1f}ms: {}", label, duration, exc)
                raise

        return wrapper
    return decorator
