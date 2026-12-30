from pydantic import Field

from ...core.schemas import DateRange
from .models import EventKind


class EventIn(DateRange):
    title: str = Field(min_length=1, max_length=150)
    kind: EventKind
    description: str = Field("", max_length=2000)
