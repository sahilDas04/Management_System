"""Who can reach what. Every API route must refuse visitors, and staff routes must refuse families."""

import re

import pytest

from app.main import app

PUBLIC = {
    "/api/auth/site", "/api/auth/login", "/api/auth/logout", "/api/auth/forgot-password",
    "/api/auth/reset-password", "/api/health",
}  # fmt: skip
# Routes families may call. Anything new must be added here deliberately.
SHARED = re.compile(
    r"/api/(auth/.*|me/contact|dashboard|search|calendar|books|notices(/\{.*)?|exams"
    r"|exams/\{exam_id\}|exams/\{exam_id\}/report-card/.*|leave|leave/\{leave_id\}/cancel"
    r"|fees/\{fee_id\}|payments/\{payment_id\}|timetable/mine|photos/.*"
    r"|homework/\{homework_id\}/submission|homework/submissions/\{submission_id\}/file"
    r"|teachers/\{teacher_id\}|students/\{student_id\}(/.*)?)$"
)
ROUTES = sorted(
    (method.upper(), path)
    for path, methods in app.openapi()["paths"].items()
    for method in methods
    if path not in PUBLIC
)


def call(client, method, path):
    return client.request(
        method, re.sub(r"\{kind\}", "students", re.sub(r"\{(?!kind)\w+\}", "1", path))
    )


def test_there_are_routes():
    assert len(ROUTES) > 90


def test_every_route_needs_a_login(school):
    c = school.anonymous()
    open_routes = [(m, p) for m, p in ROUTES if call(c, m, p).status_code != 401]
    assert open_routes == []


@pytest.mark.parametrize("who", ["sam", "pat"])
def test_families_cannot_reach_staff_routes(school, who):
    c = school.login(who)
    writes_to_shared = {
        ("POST", "/api/exams"), ("PUT", "/api/exams/{exam_id}"), ("DELETE", "/api/exams/{exam_id}"),
        ("POST", "/api/books"), ("PUT", "/api/fees/{fee_id}"), ("DELETE", "/api/fees/{fee_id}"),
        ("PUT", "/api/students/{student_id}"), ("PUT", "/api/teachers/{teacher_id}"),
        ("POST", "/api/students/{student_id}/parents"),
        ("DELETE", "/api/students/{student_id}/parents/{user_id}"),
        ("POST", "/api/students/{student_id}/behaviour"),
    }  # fmt: skip
    staff = [r for r in ROUTES if not SHARED.match(r[1]) or r in writes_to_shared]
    reached = [(m, p) for m, p in staff if call(c, m, p).status_code != 403]
    assert reached == []


def test_teachers_cannot_reach_admin_routes(school):
    c = school.login("ann")
    admin_only = [
        ("GET", "/api/users"), ("POST", "/api/users"), ("GET", "/api/audit"),
        ("GET", "/api/fees"), ("GET", "/api/fees/export"), ("POST", "/api/fees/assign"),
        ("POST", "/api/fees/1/payments"), ("GET", "/api/payments/1"), ("POST", "/api/students"),
        ("PUT", "/api/students/1"), ("POST", "/api/students/import"), ("GET", "/api/teachers"),
        ("POST", "/api/enrollments"), ("POST", "/api/enrollments/promote"), ("POST", "/api/exams"),
        ("POST", "/api/timetable"), ("GET", "/api/timetable/section"), ("POST", "/api/events"),
        ("POST", "/api/books"), ("POST", "/api/loans"), ("GET", "/api/loans"),
        ("PUT", "/api/users/1/active"), ("POST", "/api/users/1/reset-password"),
        ("POST", "/api/grade-scales"), ("POST", "/api/fee-types"), ("DELETE", "/api/years/1"),
        ("GET", f"/api/students/{school.sam.student_id}/fees"),
    ]  # fmt: skip
    assert [(m, p) for m, p in admin_only if c.request(m, p).status_code != 403] == []


def test_people_only_see_their_own_students(school):
    sam, sue = school.sam.student_id, school.sue.student_id
    views = ["", "/attendance", "/results", "/homework", "/timetable", "/behaviour", "/loans"]
    for who in ("sam", "pat", "ann"):
        c = school.login(who)
        for view in views:
            assert c.get(f"/api/students/{sam}{view}").status_code == 200, (who, view)
            assert c.get(f"/api/students/{sue}{view}").status_code == 404, (who, view)
    for who in ("sam", "pat"):
        c = school.login(who)
        assert c.get(f"/api/students/{sam}/fees").status_code == 200
        assert c.get(f"/api/students/{sue}/fees").status_code == 404
    names = [s["name"] for s in school.login("ann").get("/api/students").json()["items"]]
    assert names == ["Sam Test"]
    assert school.login("ann").get("/api/search?q=sue").json()["students"] == []


def test_teacher_profile_is_private(school):
    assert school.login("ann").get(f"/api/teachers/{school.ann.id}").status_code == 200
    assert school.login("ann").get(f"/api/teachers/{school.bob.id}").status_code == 404
