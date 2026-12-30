"""Routes for simple admin-managed tables."""

from collections.abc import Callable

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..core.db import DB
from ..core.queries import get_or_404
from ..features.auth.deps import Admin


def plain(obj) -> dict:
    return {c.key: getattr(obj, c.key) for c in obj.__mapper__.column_attrs}


def add_crud(
    router: APIRouter,
    path: str,
    model,
    schema: type[BaseModel],
    query: Callable[[], object],
    render: Callable = plain,
    before_save: Callable[[Session, BaseModel, int | None], None] | None = None,
    before_delete: Callable[[Session, object], None] | None = None,
) -> None:
    label = path.strip("/").replace("-", " ")

    @router.get(path, name=f"List {label}")
    def list_all(db: DB, _: Admin):
        return [render(row) for row in db.scalars(query()).unique()]

    @router.post(path, status_code=201, name=f"Create {label}")
    def create(body: schema, db: DB, _: Admin):
        if before_save:
            before_save(db, body, None)
        obj = model(**body.model_dump())
        db.add(obj)
        db.commit()
        return render(obj)

    @router.put(path + "/{item_id}", name=f"Update {label}")
    def update(item_id: int, body: schema, db: DB, _: Admin):
        obj = get_or_404(db, model, item_id)
        if before_save:
            before_save(db, body, item_id)
        for key, value in body.model_dump().items():
            setattr(obj, key, value)
        db.commit()
        db.expire(obj)
        return render(obj)

    @router.delete(path + "/{item_id}", status_code=204, name=f"Delete {label}")
    def delete(item_id: int, db: DB, _: Admin):
        obj = get_or_404(db, model, item_id)
        if before_delete:
            before_delete(db, obj)
        db.delete(obj)
        db.commit()
