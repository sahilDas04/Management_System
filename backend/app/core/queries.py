"""Lookups, paging and text search used by every feature."""

from typing import Annotated

from fastapi import Depends, Query
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from .errors import not_found


def get_or_404(db: Session, model, key: int, what: str | None = None, **options):
    obj = db.get(model, key, **options)
    if obj is None:
        raise not_found(what or model.__name__)
    return obj


class Paging:
    def __init__(
        self,
        page: Annotated[int, Query(ge=1, le=100_000)] = 1,
        size: Annotated[int, Query(ge=1, le=100)] = 20,
    ):
        self.page, self.size = page, size

    def run(self, db: Session, query: Select, render) -> dict:
        total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
        rows = db.scalars(query.limit(self.size).offset((self.page - 1) * self.size)).unique()
        return {
            "items": [render(r) for r in rows],
            "total": total,
            "page": self.page,
            "size": self.size,
        }


Page = Annotated[Paging, Depends()]


def contains(column, term: str):
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return column.ilike(f"%{escaped}%", escape="\\")
