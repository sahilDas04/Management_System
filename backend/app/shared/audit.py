"""Automatic change history.

Every insert, update and delete that goes through a request session is written
to audit_log in the same transaction, so no route can forget to record one.
"""

import enum
from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import event, insert, inspect
from sqlalchemy.orm import Session

from .models import AuditLog

SKIP = {"audit_log", "auth_sessions", "login_failures", "password_resets", "stored_files"}
# Bulk daily entry: a first entry is routine, a later change to it is not.
CHANGES_ONLY = {"attendance", "marks"}
HIDDEN = {"password_hash"}
NOISE = {"updated_at", "created_at", "last_login"}


def _plain(value):
    if isinstance(value, enum.Enum):
        return value.value
    if isinstance(value, (date, datetime, time, Decimal)):
        return str(value)
    if isinstance(value, str) and len(value) > 200:
        return value[:200] + "…"
    return value


def _entry(session: Session, action: str, obj, changes: dict) -> dict:
    key = inspect(obj).mapper.primary_key_from_instance(obj)
    return {
        "actor_id": session.info.get("actor_id"),
        "actor_name": session.info.get("actor_name", "System"),
        "action": action,
        "entity": obj.__tablename__,
        "entity_id": "/".join(str(k) for k in key),
        "changes": changes,
    }


def _updates(obj) -> dict:
    state, changes = inspect(obj), {}
    for column in state.mapper.column_attrs:
        name = column.key
        history = state.attrs[name].history
        if name in NOISE or not history.has_changes():
            continue
        old = history.deleted[0] if history.deleted else None
        new = history.added[0] if history.added else None
        if old == new:
            continue
        changes[name] = ["hidden", "hidden"] if name in HIDDEN else [_plain(old), _plain(new)]
    return changes


@event.listens_for(Session, "after_flush")
def record(session: Session, _context) -> None:
    if session.info.get("no_audit"):
        return
    rows = []
    for obj in session.new:
        if obj.__tablename__ in SKIP | CHANGES_ONLY:
            continue
        values = {
            c.key: _plain(getattr(obj, c.key))
            for c in inspect(obj).mapper.column_attrs
            if c.key not in HIDDEN | NOISE | {"id"} and getattr(obj, c.key) not in (None, "")
        }
        rows.append(_entry(session, "created", obj, values))
    for obj in session.dirty:
        if obj.__tablename__ in SKIP:
            continue
        if changes := _updates(obj):
            rows.append(_entry(session, "updated", obj, changes))
    for obj in session.deleted:
        if obj.__tablename__ in SKIP:
            continue
        values = {
            c.key: _plain(getattr(obj, c.key))
            for c in inspect(obj).mapper.column_attrs
            if c.key not in HIDDEN | NOISE | {"id"}
        }
        rows.append(_entry(session, "deleted", obj, values))
    if rows:
        session.connection().execute(insert(AuditLog), rows)
