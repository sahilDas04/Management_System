from decimal import Decimal

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import selectinload

from ...core.clock import today
from ...core.errors import not_found
from ...core.queries import contains, get_or_404
from ...shared.crud import plain
from ...shared.refs import section_ref, student_ref
from ..academics.models import Enrollment, Section
from ..auth.models import Role, User
from ..people.access import own_student_ids
from ..people.models import Student
from .models import FeeStructure, Payment, StudentFee

PAID = (
    select(func.coalesce(func.sum(Payment.amount), 0))
    .where(Payment.student_fee_id == StudentFee.id)
    .correlate(StudentFee)
    .scalar_subquery()
)


def fee_status(due: Decimal, paid: Decimal, due_date) -> str:
    if paid >= due:
        return "PAID"
    if due_date < today():
        return "OVERDUE"
    return "PARTIAL" if paid > 0 else "PENDING"


def fee_row(fee: StudentFee, paid: Decimal) -> dict:
    return {
        "id": fee.id,
        "student": student_ref(fee.enrollment.student),
        "section": section_ref(fee.enrollment.section),
        "year": fee.structure.year.name,
        "fee_type": fee.structure.fee_type.name,
        "amount_due": fee.amount_due,
        "paid": paid,
        "balance": fee.amount_due - paid,
        "due_date": fee.due_date,
        "status": fee_status(fee.amount_due, paid, fee.due_date),
    }


def with_details(query: Select) -> Select:
    return query.options(
        selectinload(StudentFee.enrollment).selectinload(Enrollment.student),
        selectinload(StudentFee.structure),
    )


def structure_row(s: FeeStructure) -> dict:
    return plain(s) | {
        "fee_type": s.fee_type.name,
        "year": s.year.name,
        "classroom": s.classroom.name,
    }


def filtered(q: str, status: str, year_id, classroom_id, section_id) -> Select:
    query = (
        select(StudentFee, PAID.label("paid"))
        .join(Enrollment, Enrollment.id == StudentFee.enrollment_id)
        .join(Section, Section.id == Enrollment.section_id)
        .join(Student, Student.id == Enrollment.student_id)
        .join(User, User.id == Student.user_id)
    )
    if q := q.strip():
        full_name = func.concat(User.first_name, " ", User.last_name)
        query = query.where(
            or_(*(contains(c, q) for c in (full_name, Student.admission_number, User.email)))
        )
    if year_id:
        query = query.where(Enrollment.year_id == year_id)
    if classroom_id:
        query = query.where(Section.classroom_id == classroom_id)
    if section_id:
        query = query.where(Enrollment.section_id == section_id)
    due, unpaid = StudentFee.amount_due, PAID < StudentFee.amount_due
    conditions = {
        "PAID": [due <= PAID],
        "UNPAID": [unpaid],
        "OVERDUE": [unpaid, StudentFee.due_date < today()],
        "PARTIAL": [unpaid, PAID > 0, StudentFee.due_date >= today()],
        "PENDING": [unpaid, PAID == 0, StudentFee.due_date >= today()],
    }
    return query.where(*conditions.get(status, []))


def visible_fee(db, user: User, fee_id: int) -> tuple[StudentFee, Decimal]:
    query = select(StudentFee, PAID).where(StudentFee.id == fee_id)
    if user.role != Role.ADMIN:
        query = query.join(Enrollment, Enrollment.id == StudentFee.enrollment_id).where(
            Enrollment.student_id.in_(own_student_ids(user))
        )
    row = db.execute(with_details(query)).one_or_none()
    if not row:
        raise not_found("Fee")
    return row.tuple()


def payment_row(p: Payment) -> dict:
    return plain(p) | {"received_by": p.received_by.full_name if p.received_by else None}


def lock_fee(db, fee_id: int) -> tuple[StudentFee, Decimal]:
    """Hold the fee row so two payments cannot both spend the same balance."""
    fee = get_or_404(db, StudentFee, fee_id, "Fee", with_for_update=True)
    paid = db.scalar(
        select(func.coalesce(func.sum(Payment.amount), 0)).where(Payment.student_fee_id == fee_id)
    )
    return fee, Decimal(paid)
