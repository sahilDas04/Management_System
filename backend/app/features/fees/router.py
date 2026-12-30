import secrets
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from ...core.clock import today
from ...core.db import DB
from ...core.errors import Problem, forbidden, invalid
from ...core.queries import Page, get_or_404
from ...shared.crud import add_crud
from ...shared.files import csv_response
from ..academics.models import Enrollment, Section
from ..auth.deps import Admin, CurrentUser
from ..auth.models import Role, User
from ..people.access import visible_student
from ..people.models import Student
from .models import FeeStructure, FeeType, Payment, StudentFee
from .schemas import FeeAssignIn, FeeStructureIn, FeeTypeIn, PaymentIn, StudentFeeIn
from .service import (
    PAID,
    fee_row,
    filtered,
    lock_fee,
    payment_row,
    structure_row,
    visible_fee,
    with_details,
)

router = APIRouter(tags=["fees"])
FeeStatus = Literal["", "PAID", "PARTIAL", "PENDING", "OVERDUE", "UNPAID"]


add_crud(router, "/fee-types", FeeType, FeeTypeIn, lambda: select(FeeType).order_by(FeeType.name))


add_crud(
    router, "/fee-structures", FeeStructure, FeeStructureIn,
    lambda: select(FeeStructure).order_by(FeeStructure.year_id.desc(), FeeStructure.due_date),
    structure_row,
)  # fmt: skip


@router.post("/fees/assign")
def assign_fee(body: FeeAssignIn, db: DB, _: Admin):
    """Bill every active student of the class (or one section) who is not billed yet."""
    structure = get_or_404(
        db, FeeStructure, body.fee_structure_id, "Fee structure",
        with_for_update={"of": FeeStructure},
    )  # fmt: skip
    query = (
        select(Enrollment.id)
        .join(Section, Section.id == Enrollment.section_id)
        .join(Enrollment.student)
        .join(Student.user)
        .where(
            Enrollment.year_id == structure.year_id,
            Section.classroom_id == structure.classroom_id,
            User.is_active,
            Enrollment.id.not_in(
                select(StudentFee.enrollment_id).where(StudentFee.fee_structure_id == structure.id)
            ),
        )
    )
    if body.section_id:
        section = get_or_404(db, Section, body.section_id)
        if section.classroom_id != structure.classroom_id:
            raise invalid(section_id="This section is not part of the fee's class.")
        query = query.where(Enrollment.section_id == body.section_id)
    ids = db.scalars(query).all()
    db.add_all(
        StudentFee(
            enrollment_id=i, fee_structure_id=structure.id, amount_due=structure.amount,
            due_date=structure.due_date,
        )
        for i in ids
    )  # fmt: skip
    db.commit()
    return {"assigned": len(ids)}


SearchText = Annotated[str, Query(max_length=100)]


@router.get("/fees")
def list_fees(
    db: DB, _: Admin, page: Page, q: SearchText = "", status: FeeStatus = "",
    year_id: int | None = None, classroom_id: int | None = None, section_id: int | None = None,
    sort: Literal["due", "-due", "student", "amount", "-amount"] = "due",
):  # fmt: skip
    query = filtered(q, status, year_id, classroom_id, section_id)
    totals = query.with_only_columns(
        func.count(), func.coalesce(func.sum(StudentFee.amount_due), 0),
        func.coalesce(func.sum(PAID), 0),
        maintain_column_froms=True,
    )  # fmt: skip
    count, due, paid = db.execute(totals).one()
    order = {
        "due": StudentFee.due_date.asc(), "-due": StudentFee.due_date.desc(),
        "student": User.first_name.asc(), "amount": StudentFee.amount_due.asc(),
        "-amount": StudentFee.amount_due.desc(),
    }[sort]  # fmt: skip
    rows = db.execute(
        with_details(query)
        .order_by(order, StudentFee.id)
        .limit(page.size)
        .offset((page.page - 1) * page.size)
    )
    return {
        "items": [fee_row(fee, amount) for fee, amount in rows],
        "total": count,
        "page": page.page,
        "size": page.size,
        "totals": {"due": due, "paid": paid, "balance": due - paid},
    }


@router.get("/fees/export")
def export_fees(
    db: DB, _: Admin, q: SearchText = "", status: FeeStatus = "", year_id: int | None = None,
    classroom_id: int | None = None, section_id: int | None = None,
):  # fmt: skip
    query = with_details(filtered(q, status, year_id, classroom_id, section_id))
    header = [
        "Admission number", "Student", "Academic year", "Class", "Fee type", "Amount due",
        "Paid", "Balance", "Due date", "Status",
    ]  # fmt: skip
    rows = (fee_row(fee, paid) for fee, paid in db.execute(query.order_by(StudentFee.due_date)))
    return csv_response(
        "fee-report.csv",
        header,
        (
            [
                r["student"]["admission_number"], r["student"]["name"], r["year"],
                r["section"]["label"], r["fee_type"], r["amount_due"], r["paid"], r["balance"],
                r["due_date"], r["status"].title(),
            ]
            for r in rows
        ),
    )  # fmt: skip


@router.get("/fees/{fee_id}")
def get_fee(fee_id: int, db: DB, user: CurrentUser):
    fee, paid = visible_fee(db, user, fee_id)
    return fee_row(fee, paid) | {"payments": [payment_row(p) for p in fee.payments]}


@router.put("/fees/{fee_id}")
def update_fee(fee_id: int, body: StudentFeeIn, db: DB, _: Admin):
    fee, paid = lock_fee(db, fee_id)
    if body.amount_due < paid:
        raise invalid(amount_due=f"{paid} has already been paid.")
    fee.amount_due, fee.due_date = body.amount_due, body.due_date
    db.commit()
    return fee_row(fee, paid)


@router.delete("/fees/{fee_id}", status_code=204)
def delete_fee(fee_id: int, db: DB, _: Admin):
    fee, paid = lock_fee(db, fee_id)
    if paid:
        raise Problem("A fee with payments is part of the financial record and stays.", 409)
    db.delete(fee)
    db.commit()


@router.post("/fees/{fee_id}/payments", status_code=201)
def record_payment(fee_id: int, body: PaymentIn, db: DB, admin: Admin):
    fee, paid = lock_fee(db, fee_id)
    balance = fee.amount_due - paid
    if balance <= 0:
        raise Problem("This fee is already fully paid.", 409)
    if body.amount > balance:
        raise invalid(amount=f"The outstanding balance is {balance}.")
    if body.payment_date > today():
        raise invalid(payment_date="The payment date cannot be in the future.")
    payment = Payment(
        student_fee_id=fee_id, received_by_id=admin.id,
        receipt_number=f"RCPT-{secrets.token_hex(6).upper()}", **body.model_dump(),
    )  # fmt: skip
    db.add(payment)
    db.commit()
    return payment_row(payment)


@router.get("/payments/{payment_id}")
def receipt(payment_id: int, db: DB, user: CurrentUser):
    if user.role == Role.TEACHER:
        raise forbidden()
    payment = get_or_404(db, Payment, payment_id, "Receipt")
    fee, paid = visible_fee(db, user, payment.student_fee_id)
    return {"payment": payment_row(payment), "fee": fee_row(fee, paid)}


@router.get("/students/{student_id}/fees")
def student_fees(student_id: int, db: DB, user: CurrentUser):
    if user.role == Role.TEACHER:
        raise forbidden()
    visible_student(db, user, student_id)
    query = (
        select(StudentFee, PAID)
        .join(Enrollment, Enrollment.id == StudentFee.enrollment_id)
        .where(Enrollment.student_id == student_id)
        .order_by(StudentFee.due_date.desc())
        .options(selectinload(StudentFee.payments))
    )
    rows = db.execute(with_details(query)).all()
    due, paid = sum(f.amount_due for f, _ in rows), sum(p for _, p in rows)
    return {
        "items": [
            fee_row(f, p) | {"payments": [payment_row(x) for x in f.payments]} for f, p in rows
        ],
        "totals": {"due": due, "paid": paid, "balance": due - paid},
    }
