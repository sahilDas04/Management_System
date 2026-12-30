"""The current moment, and today's date where the school is."""

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from .config import get_settings


def now() -> datetime:
    return datetime.now(UTC)


def today() -> date:
    return datetime.now(ZoneInfo(get_settings().school_timezone)).date()
