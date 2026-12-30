from fastapi import APIRouter
from sqlalchemy import select

from ...core.clock import today
from ...core.db import DB
from ...core.errors import invalid, not_found
from ...core.queries import get_or_404
from ...shared.crud import plain
from ..auth.deps import CurrentUser, Staff
from ..auth.models import Role
from ..people.access import visible_student
from .models import BehaviourNote
from .schemas import BehaviourIn

router = APIRouter(tags=["conduct"])


@router.get("/students/{student_id}/behaviour")
def list_behaviour(student_id: int, db: DB, user: CurrentUser):
    visible_student(db, user, student_id)
    notes = db.scalars(
        select(BehaviourNote)
        .where(BehaviourNote.student_id == student_id)
        .order_by(BehaviourNote.date.desc(), BehaviourNote.id.desc())
    )
    return [
        plain(n)
        | {
            "author": n.author.full_name if n.author else None,
            "can_delete": user.role == Role.ADMIN
            or (user.role == Role.TEACHER and n.author_id == user.id),
        }
        for n in notes
    ]


@router.post("/students/{student_id}/behaviour", status_code=201)
def add_behaviour(student_id: int, body: BehaviourIn, db: DB, user: Staff):
    visible_student(db, user, student_id)
    if body.date > today():
        raise invalid(date="The date cannot be in the future.")
    note = BehaviourNote(student_id=student_id, author_id=user.id, **body.model_dump())
    db.add(note)
    db.commit()
    return plain(note)


@router.delete("/behaviour/{note_id}", status_code=204)
def delete_behaviour(note_id: int, db: DB, user: Staff):
    note = get_or_404(db, BehaviourNote, note_id, "Note")
    if user.role != Role.ADMIN and note.author_id != user.id:
        raise not_found("Note")
    db.delete(note)
    db.commit()
