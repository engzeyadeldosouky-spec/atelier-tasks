"""One place that decides what "today" means for due dates and statistics."""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .config import settings


def _zone():
    """The configured zone, or None to follow the machine's local time."""
    name = (settings.timezone or "").strip()
    if not name or name.lower() == "local":
        return None
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return None


def today() -> date:
    """Today's date in APP_TIMEZONE, defaulting to the server's local time."""
    zone = _zone()
    if zone is None:
        return datetime.now().astimezone().date()
    return datetime.now(zone).date()
