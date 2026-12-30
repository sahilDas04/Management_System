from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app import models as m
from app.core.clock import today
from app.core.db import Base, SessionLocal, engine
from app.features.exams.results import DEFAULT_GRADES, grade_for
from app.main import app

from .conftest import HEADERS, School


def test_grade_boundaries():
    for threshold, grade, _ in DEFAULT_GRADES:
        assert grade_for(Decimal(threshold), [])["grade"] == grade
    assert grade_for(Decimal("89.99"), [])["grade"] == "A"
    scale = m.GradeScale(min_percentage=50, max_percentage=100, grade="OK", grade_point=1)
    assert grade_for(Decimal(60), [scale])["grade"] == "OK"
    assert grade_for(Decimal(49), [scale])["grade"] == "D"


def test_marks_and_results(school):
    exam, (paper, other) = school.exam()
    ann = school.login("ann")
    url = f"/api/papers/{paper.id}/marks"

    def save(**row):
        return ann.put(url, json={"rows": [{"enrollment_id": school.sam.id, **row}]})

    assert str(school.sam.id) in save(marks=51).json()["fields"]
    assert save(marks=-1).status_code == 422
    assert ann.get(f"/api/papers/{other.id}/marks").status_code == 403

    def outcome():
        r = ann.get(f"/api/exams/{exam.id}/results", params={"section_id": school.a.id})
        return r.json()["rows"][0]

    assert outcome()["outcome"] == "Incomplete"
    for row, expected in (
        ({"marks": 19.5}, "Fail"),
        ({"marks": 20}, "Pass"),
        ({"is_absent": True}, "Incomplete"),
        ({"marks": 45}, "Pass"),
    ):
        assert save(**row).status_code == 200
        assert outcome()["outcome"] == expected
    assert (outcome()["percentage"], outcome()["grade"], outcome()["position"]) == (90, "A+", 1)
    forbidden = ann.get(f"/api/exams/{exam.id}/results", params={"section_id": school.b.id})
    assert forbidden.status_code == 403
    export = ann.get(f"/api/exams/{exam.id}/results/export", params={"section_id": school.a.id})
    assert "Sam Test" in export.text
    assert save(marks=None).status_code == 200
    assert outcome()["outcome"] == "Incomplete"


def test_unpublished_results_stay_hidden(school, db):
    exam, _ = school.exam(published=False)
    sam, card = school.login("sam"), f"/api/exams/{exam.id}/report-card/{school.sam.student_id}"
    assert sam.get(card).status_code == 404
    assert sam.get("/api/exams").json()["total"] == 0
    assert sam.get(f"/api/students/{school.sam.student_id}/results").json() == []
    exam.is_published = True
    db.commit()
    assert sam.get(card).status_code == 200
    assert sam.get(f"/api/exams/{exam.id}/report-card/{school.sue.student_id}").status_code == 404
    assert len(sam.get(f"/api/exams/{exam.id}").json()["papers"]) == 1


def test_exam_with_marks_is_protected(school):
    exam, (paper, _) = school.exam()
    root = school.login("root")
    rows = {"rows": [{"enrollment_id": school.sam.id, "marks": 45}]}
    root.put(f"/api/papers/{paper.id}/marks", json=rows)
    assert root.delete(f"/api/exams/{exam.id}").status_code == 409
    assert root.delete(f"/api/papers/{paper.id}").status_code == 409
    body = {"section_id": school.a.id, "subject_id": school.maths.id, "pass_marks": 20}
    low = root.put(f"/api/papers/{paper.id}", json=body | {"max_marks": 40})
    assert "max_marks" in low.json()["fields"]


def test_fee_assignment_is_idempotent(school):
    c = school.login("root")
    kind = c.post("/api/fee-types", json={"name": "Tuition"}).json()["id"]
    structure = c.post(
        "/api/fee-structures",
        json={
            "fee_type_id": kind, "year_id": school.year.id, "classroom_id": school.classroom.id,
            "amount": "250.50", "due_date": str(today()),
        },
    ).json()["id"]  # fmt: skip
    one = {"fee_structure_id": structure, "section_id": school.a.id}
    assert c.post("/api/fees/assign", json=one).json() == {"assigned": 1}
    assert c.post("/api/fees/assign", json={"fee_structure_id": structure}).json()["assigned"] == 1
    assert c.post("/api/fees/assign", json={"fee_structure_id": structure}).json()["assigned"] == 0
    assert c.get("/api/fees").json()["totals"]["due"] == 501
    assert c.delete(f"/api/fee-structures/{structure}").status_code == 409


def pay(client, fee, amount, **extra):
    body = {"amount": str(amount), "payment_date": str(today()), **extra}
    return client.post(f"/api/fees/{fee.id}/payments", json=body)


def test_payments_and_status(school):
    fee, c = school.fee(school.sam), school.login("root")
    url = f"/api/fees/{fee.id}"
    assert c.get(url).json()["status"] == "PENDING"
    assert "amount" in pay(c, fee, "100.01").json()["fields"]
    assert pay(c, fee, 0).status_code == 422
    assert pay(c, fee, 1, payment_date=str(today() + timedelta(days=2))).status_code == 422
    receipt = pay(c, fee, 40).json()
    assert c.get(url).json()["status"] == "PARTIAL"
    assert c.put(url, json={"amount_due": "30", "due_date": str(today())}).status_code == 422
    assert c.delete(url).status_code == 409
    c.put(url, json={"amount_due": "100", "due_date": str(today() - timedelta(days=1))})
    assert c.get(url).json()["status"] == "OVERDUE"
    for status, total in (("OVERDUE", 1), ("PAID", 0), ("PARTIAL", 0), ("UNPAID", 1)):
        assert c.get("/api/fees", params={"status": status}).json()["total"] == total
    pay(c, fee, 60)
    assert c.get(url).json()["status"] == "PAID"
    assert pay(c, fee, 1).status_code == 409
    assert "Sam Test" in c.get("/api/fees/export").text
    link = f"/api/payments/{receipt['id']}"
    assert school.login("sam").get(link).status_code == 200
    assert school.login("pat").get(link).status_code == 200
    assert school.login("sue").get(link).status_code == 404


@pytest.fixture
def live_school():
    """Really committed data, for tests that need separate connections."""
    with SessionLocal() as db:
        yield School(db, lambda: TestClient(app, base_url="http://127.0.0.1", headers=HEADERS))
    with engine.begin() as connection:
        names = ", ".join(t.name for t in Base.metadata.sorted_tables)
        connection.exec_driver_sql(f"TRUNCATE {names} CASCADE")


def test_simultaneous_payments_cannot_overpay(live_school):
    fee = live_school.fee(live_school.sam)
    c = live_school.login("root")
    with ThreadPoolExecutor(6) as pool:
        codes = sorted(r.status_code for r in pool.map(lambda _: pay(c, fee, 60), range(6)))
    assert codes == [201, 422, 422, 422, 422, 422]
    with SessionLocal() as db:
        assert db.scalar(select(func.sum(m.Payment.amount))) == 60


def test_simultaneous_registers_do_not_collide(live_school):
    s = live_school
    c = s.login("ann")
    body = {
        "year_id": s.year.id, "section_id": s.a.id, "date": str(today()),
        "rows": [{"enrollment_id": s.sam.id, "status": "PRESENT"}],
    }  # fmt: skip
    with ThreadPoolExecutor(6) as pool:
        saves = pool.map(lambda _: c.put("/api/attendance/register", json=body), range(6))
        assert {r.status_code for r in saves} == {200}
