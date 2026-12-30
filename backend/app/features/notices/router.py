from typing import Literal

from fastapi import APIRouter

from ...core.db import DB
from ...core.errors import forbidden, not_found
from ...core.queries import Page
from ..auth.deps import CurrentUser
from .models import Audience, Notice
from .schemas import NoticeIn
from .service import can_publish, editable_notice, notice_row, readable

router = APIRouter(tags=["notices"])


@router.get("/notices")
def list_notices(
    db: DB, user: CurrentUser, page: Page, status: Literal["", "published", "draft"] = "",
    audience: Audience | None = None,
):  # fmt: skip
    query = readable(user)
    if status:
        query = query.where(Notice.is_published == (status == "published"))
    if audience:
        query = query.where(Notice.audience == audience)
    query = query.order_by(Notice.publish_date.desc(), Notice.id.desc())
    return page.run(db, query, lambda n: notice_row(n, user))


@router.get("/notices/{notice_id}")
def get_notice(notice_id: int, db: DB, user: CurrentUser):
    notice = db.scalar(readable(user).where(Notice.id == notice_id))
    if not notice:
        raise not_found("Notice")
    return notice_row(notice, user)


@router.post("/notices", status_code=201)
def create_notice(body: NoticeIn, db: DB, user: CurrentUser):
    if not can_publish(user):
        raise forbidden("You do not have permission to publish notices.")
    notice = Notice(**body.model_dump(), author_id=user.id)
    db.add(notice)
    db.commit()
    return notice_row(notice, user)


@router.put("/notices/{notice_id}")
def update_notice(notice_id: int, body: NoticeIn, db: DB, user: CurrentUser):
    notice = editable_notice(db, user, notice_id)
    for key, value in body.model_dump().items():
        setattr(notice, key, value)
    db.commit()
    db.refresh(notice)
    return notice_row(notice, user)


@router.delete("/notices/{notice_id}", status_code=204)
def delete_notice(notice_id: int, db: DB, user: CurrentUser):
    db.delete(editable_notice(db, user, notice_id))
    db.commit()
