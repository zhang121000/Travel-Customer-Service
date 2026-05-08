from __future__ import annotations

import sys
from pathlib import Path

from loguru import logger as _loguru_logger


def setup_logging(*, log_file: str | None = None, level: str = "INFO") -> None:
    """Configure structured logging for the AI service.

    In development: colored console output.
    Set ``log_file`` for file-based JSON logging in production.
    """
    _loguru_logger.remove()

    _loguru_logger.add(
        sys.stderr,
        format="<green>{time:HH:mm:ss}</green> | <level>{level:<7}</level> | <cyan>{name}</cyan> | <level>{message}</level>",
        level=level,
        colorize=True,
    )

    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        _loguru_logger.add(
            log_path,
            format="{time} | {level} | {name} | {message}",
            level=level,
            rotation="10 MB",
            retention="7 days",
            serialize=False,
        )


def get_logger(name: str):
    """Return a logger bound to the given module name."""
    return _loguru_logger.bind(name=name)
