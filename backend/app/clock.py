"""The time, read in one place so that the tests can move it."""
from __future__ import annotations

from datetime import datetime, timezone


def now() -> datetime:
    return datetime.now(timezone.utc)


def iso(moment: datetime) -> str:
    """How a moment is stored and sent. Text of this form sorts like the moments themselves."""
    return moment.isoformat(timespec="seconds")
