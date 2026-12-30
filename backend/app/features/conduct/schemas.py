from pydantic import Field

from ...core.schemas import Input, SaneDate
from .models import BehaviourKind


class BehaviourIn(Input):
    kind: BehaviourKind
    note: str = Field(min_length=3, max_length=500)
    date: SaneDate
