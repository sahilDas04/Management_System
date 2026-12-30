from pydantic import Field, model_validator

from ...core.schemas import Id, Input, LongText, SaneDate
from .models import Audience


class NoticeIn(Input):
    title: str = Field(min_length=1, max_length=200)
    description: LongText = Field(min_length=1)
    publish_date: SaneDate
    expiry_date: SaneDate | None = None
    audience: Audience = Audience.ALL
    classroom_id: Id | None = None
    is_published: bool = False

    @model_validator(mode="after")
    def consistent(self):
        if self.expiry_date and self.expiry_date < self.publish_date:
            raise ValueError("The expiry date cannot be before the publish date.")
        if self.audience != Audience.CLASS:
            self.classroom_id = None
        elif not self.classroom_id:
            raise ValueError("Choose the class this notice is for.")
        return self
