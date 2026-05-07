"""Shared utility functions for the AI module."""

from __future__ import annotations

import random
from datetime import datetime


def _now() -> datetime:
    """Return the current local datetime."""
    return datetime.now()


def _make_no(prefix: str) -> str:
    """Generate a unique number string with the given prefix.

    Uses a microsecond timestamp plus 4 random digits to avoid collisions
    under high concurrency.
    """
    suffix = f"{random.randint(0, 9999):04d}"
    return f"{prefix}{_now().strftime('%Y%m%d%H%M%S%f')}{suffix}"
