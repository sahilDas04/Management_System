from datetime import timedelta

from app import models as m
from app.core.clock import today
from app.scripts.legacy import import_django
from app.scripts.seed import seed_demo


def homework(school, **extra):
    return {
        "year_id": school.year.id, "section_id": school.a.id, "subject_id": school.maths.id,
        "title": "Sums", "due_date": str(today()), "max_marks": 10,
    } | extra  # fmt: skip


def test_homework_flow(school):
    ann, sam = school.login("ann"), school.login("sam")
    assert (
        ann.post("/api/homework", json=homework(school, section_id=school.b.id)).status_code == 403
    )
    assert (
        ann.post("/api/homework", json=homework(school, subject_id=school.art.id)).status_code
        == 403
    )
    item = ann.post("/api/homework", json=homework(school)).json()["id"]
    url = f"/api/homework/{item}/submission"
    assert "answer" in sam.put(url, data={"answer": " "}).json()["fields"]
    fake = sam.put(url, files={"file": ("x.pdf", b"<html>")})
    assert "file" in fake.json()["fields"]
    done = sam.put(url, data={"answer": "42"}, files={"file": ("../w.pdf", b"%PDF-1.4 hi")}).json()
    assert done["file"]["name"] == "w.pdf" and not done["late"]
    kept = sam.put(url, data={"answer": "43", "keep_file": "true"}).json()
    assert kept["file"]
    file = f"/api/homework/submissions/{done['id']}/file"
    for who, code in (("ann", 200), ("pat", 200), ("bob", 404), ("sue", 404)):
        assert school.login(who).get(file).status_code == code, who
    assert "attachment" in ann.get(file).headers["content-disposition"]
    assert school.login("sue").put(url, data={"answer": "x"}).status_code == 404
    assert school.login("pat").put(url, data={"answer": "x"}).status_code == 403
    review = f"/api/homework/submissions/{done['id']}/review"
    assert "marks" in ann.put(review, json={"marks": 11}).json()["fields"]
    assert school.login("bob").put(review, json={"marks": 1}).status_code == 404
    assert ann.put(review, json={"marks": 9, "feedback": "Good"}).status_code == 200
    assert sam.put(url, data={"answer": "again"}).status_code == 409
    mine = sam.get(f"/api/students/{school.sam.student_id}/homework").json()
    assert mine[0]["submission"]["marks"] == 9
    assert ann.get("/api/homework").json()["items"][0]["to_review"] == 0
    assert ann.delete(f"/api/homework/{item}").status_code == 204


def test_behaviour_notes(school):
    url = f"/api/students/{school.sam.student_id}/behaviour"
    body = {"kind": "MERIT", "note": "Kind", "date": str(today())}
    ann = school.login("ann")
    note = ann.post(url, json=body).json()["id"]
    assert school.login("bob").post(url, json=body).status_code == 404
    assert school.login("pat").get(url).json()[0]["note"] == "Kind"
    assert school.login("bob").delete(f"/api/behaviour/{note}").status_code == 404
    assert ann.delete(f"/api/behaviour/{note}").status_code == 204


def test_library(school):
    c = school.login("root")
    book = c.post("/api/books", json={"title": "Atlas", "copies": 1}).json()["id"]
    loan = {
        "book_id": book, "student_id": school.sam.student_id,
        "due_on": str(today() + timedelta(days=7)),
    }  # fmt: skip
    first = c.post("/api/loans", json=loan).json()["id"]
    second = c.post("/api/loans", json=loan | {"student_id": school.sue.student_id})
    assert "book_id" in second.json()["fields"]
    assert c.put(f"/api/books/{book}", json={"title": "Atlas", "copies": 0}).status_code == 422
    assert c.get("/api/books").json()["items"][0]["available"] == 0
    assert c.post(f"/api/loans/{first}/return").status_code == 200
    assert c.post(f"/api/loans/{first}/return").status_code == 409
    assert c.delete(f"/api/books/{book}").status_code == 409
    assert len(school.login("sam").get(f"/api/students/{school.sam.student_id}/loans").json()) == 1


def test_early_warning(school, db):
    for back in range(5):
        db.add(
            m.Attendance(
                enrollment_id=school.sam.id, date=today() - timedelta(days=back),
                status=m.AttendanceStatus.ABSENT,
            )
        )  # fmt: skip
    school.fee(school.sam, due=today() - timedelta(days=40))
    rows = school.login("root").get("/api/insights/at-risk").json()
    assert [r["student"]["name"] for r in rows] == ["Sam Test"]
    assert {x["kind"] for x in rows[0]["reasons"]} == {"attendance", "fees"}
    ann = school.login("ann").get("/api/insights/at-risk").json()
    assert {x["kind"] for x in ann[0]["reasons"]} == {"attendance"}
    assert school.login("bob").get("/api/insights/at-risk").json() == []


def test_dashboards_and_calendar(school):
    span = {"start": str(today()), "end": str(today() + timedelta(days=30))}
    root = school.login("root")
    root.post("/api/events", json={
        "title": "Holi", "kind": "HOLIDAY", "start_date": str(today()), "end_date": str(today()),
    })  # fmt: skip
    for who, key in (
        ("root", "fees"),
        ("ann", "lessons"),
        ("sam", "students"),
        ("pat", "students"),
    ):
        c = school.login(who)
        data = c.get("/api/dashboard").json()
        assert key in data and data["holiday"] == "Holi", who
        assert c.get("/api/calendar", params=span).json()[0]["title"] == "Holi"
    assert "fees" not in school.login("ann").get("/api/dashboard").json()


def test_empty_school(client, db):
    """A brand-new installation has no year, classes or students."""
    from app.features.auth.security import hash_password

    db.add(
        m.User(username="first", role=m.Role.ADMIN, password_hash=hash_password("Correct-horse-9"))
    )
    db.commit()
    c = client()
    c.post("/api/auth/login", json={"username": "first", "password": "Correct-horse-9"})
    for path in ("dashboard", "options", "students", "insights/at-risk", "fees", "exams", "audit"):
        assert c.get(f"/api/{path}").status_code == 200, path


def test_demo_data_loads(db, client):
    assert "72 students" in seed_demo(db)
    c = client()
    r = c.post("/api/auth/login", json={"username": "admin", "password": "admin12345"})
    assert r.status_code == 200
    data = c.get("/api/dashboard").json()
    assert len(data["register"]) == 6 and data["at_risk"]["total"] > 0


def test_import_from_django(db, tmp_path):
    """Run against a miniature copy of the old schema."""
    import sqlite3

    path = tmp_path / "old.sqlite3"
    old = sqlite3.connect(path)
    old.executescript(LEGACY)
    old.commit()
    old.close()
    counts = import_django(db, str(path))
    assert (counts["users"], counts["enrollments"], counts["payments"]) == (2, 1, 1)
    student = db.get(m.Student, 7)
    assert student.user.username == "kid" and student.user.password_hash == "pbkdf2_x"
    assert student.current_enrollment.section.label == "G1 A"
    assert db.get(m.User, 1).role == m.Role.ADMIN
    db.add(m.Subject(name="Next id", code="N"))
    db.commit()


LEGACY = """
CREATE TABLE accounts_user (id INTEGER PRIMARY KEY, password TEXT, last_login DATETIME,
  is_superuser BOOL, username TEXT, first_name TEXT, last_name TEXT, email TEXT, is_active BOOL,
  date_joined DATETIME, role TEXT, phone TEXT, can_publish_notices BOOL);
INSERT INTO accounts_user VALUES
 (1,'pbkdf2_y',NULL,1,'boss','','','',1,'2026-01-01 00:00:00','STUDENT','',0),
 (5,'pbkdf2_x',NULL,0,'kid','Kid','','',1,'2026-01-01 00:00:00','STUDENT','',0);
CREATE TABLE students_studentprofile (id INTEGER PRIMARY KEY, user_id INT, admission_number TEXT,
  date_of_birth DATE, address TEXT, guardian_name TEXT, guardian_phone TEXT, photo TEXT,
  admission_date DATE, created_at DATETIME);
INSERT INTO students_studentprofile VALUES
 (7,5,'A1',NULL,'','','','gone.png','2026-01-01','2026-01-01 00:00:00');
CREATE TABLE teachers_teacherprofile (id INTEGER PRIMARY KEY, user_id INT, employee_id TEXT,
  qualification TEXT, joining_date DATE, address TEXT, photo TEXT, created_at DATETIME);
CREATE TABLE academics_academicyear (id INTEGER PRIMARY KEY, name TEXT, start_date DATE,
  end_date DATE, is_current BOOL);
INSERT INTO academics_academicyear VALUES (1,'Y','2026-01-01','2026-12-31',1);
CREATE TABLE academics_subject (id INTEGER PRIMARY KEY, name TEXT, code TEXT);
INSERT INTO academics_subject VALUES (3,'Maths','M');
CREATE TABLE academics_classroom (id INTEGER PRIMARY KEY, name TEXT, class_teacher_id INT);
INSERT INTO academics_classroom VALUES (1,'G1',NULL);
CREATE TABLE academics_classroom_subjects (id INTEGER PRIMARY KEY, classroom_id INT, subject_id INT);
INSERT INTO academics_classroom_subjects VALUES (1,1,3);
CREATE TABLE academics_section (id INTEGER PRIMARY KEY, classroom_id INT, name TEXT);
INSERT INTO academics_section VALUES (1,1,'A');
CREATE TABLE academics_enrollment (id INTEGER PRIMARY KEY, student_id INT, academic_year_id INT,
  classroom_id INT, section_id INT, roll_number INT, created_at DATETIME);
INSERT INTO academics_enrollment VALUES (1,7,1,1,1,1,'2026-01-01 00:00:00');
CREATE TABLE academics_teachingassignment (id INTEGER PRIMARY KEY, teacher_id INT, subject_id INT,
  classroom_id INT, section_id INT, academic_year_id INT);
CREATE TABLE attendance_attendance (id INTEGER PRIMARY KEY, enrollment_id INT, date DATE,
  status TEXT, remarks TEXT, marked_by_id INT);
INSERT INTO attendance_attendance VALUES (1,1,'2026-02-02','LATE','',1);
CREATE TABLE examinations_gradescale (id INTEGER PRIMARY KEY, name TEXT, min_percentage DECIMAL,
  max_percentage DECIMAL, grade TEXT, grade_point DECIMAL);
CREATE TABLE examinations_exam (id INTEGER PRIMARY KEY, name TEXT, academic_year_id INT,
  start_date DATE, end_date DATE, is_published BOOL);
CREATE TABLE examinations_examsubject (id INTEGER PRIMARY KEY, exam_id INT, classroom_id INT,
  section_id INT, subject_id INT, max_marks INT, pass_marks INT);
CREATE TABLE examinations_mark (id INTEGER PRIMARY KEY, exam_subject_id INT, enrollment_id INT,
  marks_obtained DECIMAL, is_absent BOOL);
CREATE TABLE fees_feetype (id INTEGER PRIMARY KEY, name TEXT, description TEXT);
INSERT INTO fees_feetype VALUES (1,'Tuition','');
CREATE TABLE fees_feestructure (id INTEGER PRIMARY KEY, fee_type_id INT, academic_year_id INT,
  classroom_id INT, amount DECIMAL, due_date DATE, late_fee_amount DECIMAL, late_fee_after_days INT);
INSERT INTO fees_feestructure VALUES (1,1,1,1,100.5,'2026-03-01',0,0);
CREATE TABLE fees_studentfee (id INTEGER PRIMARY KEY, enrollment_id INT, fee_structure_id INT,
  amount_due DECIMAL, due_date DATE, created_at DATETIME);
INSERT INTO fees_studentfee VALUES (1,1,1,100.5,'2026-03-01','2026-01-01 00:00:00');
CREATE TABLE fees_payment (id INTEGER PRIMARY KEY, student_fee_id INT, amount DECIMAL,
  payment_date DATE, method TEXT, reference TEXT, receipt_number TEXT, notes TEXT,
  received_by_id INT, created_at DATETIME);
INSERT INTO fees_payment VALUES (1,1,50.25,'2026-02-01','CASH','','R1','',1,'2026-02-01 00:00:00');
CREATE TABLE notices_notice (id INTEGER PRIMARY KEY, title TEXT, description TEXT,
  publish_date DATE, expiry_date DATE, audience TEXT, classroom_id INT, is_published BOOL,
  author_id INT, created_at DATETIME);
CREATE TABLE timetable_timetableentry (id INTEGER PRIMARY KEY, academic_year_id INT,
  classroom_id INT, section_id INT, subject_id INT, teacher_id INT, day TEXT, start_time TIME,
  end_time TIME);
"""
