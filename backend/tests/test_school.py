import csv
import io
from datetime import timedelta

from PIL import Image
from sqlalchemy import select

from app import models as m
from app.core.clock import today

NEW = {
    "username": "newkid", "first_name": "New", "last_name": "Kid", "admission_number": "S-9",
    "admission_date": "2026-01-05",
}  # fmt: skip


def test_student_create_edit_and_duplicates(school):
    c = school.login("root")
    r = c.post("/api/students", json=NEW)
    assert r.status_code == 201 and len(r.json()["temporary_password"]) >= 14
    student_id = r.json()["id"]
    again = c.post("/api/students", json=NEW | {"username": "NEWKID", "admission_number": "S-10"})
    assert "username" in again.json()["fields"]
    again = c.post("/api/students", json=NEW | {"username": "other", "admission_number": "s-9"})
    assert again.status_code == 409 and "admission_number" in again.json()["fields"]
    r = c.put(f"/api/students/{student_id}", json=NEW | {"last_name": "Changed"})
    assert r.json()["name"] == "New Changed"
    listed = c.get("/api/students", params={"q": "new changed"}).json()
    assert listed["total"] == 1
    assert c.get("/api/students", params={"q": "%"}).json()["total"] == 0


def test_student_filters_and_paging(school):
    c = school.login("root")
    for params, total in (
        ({"section_id": school.a.id}, 1),
        ({"classroom_id": school.classroom.id}, 2),
        ({"status": "inactive"}, 0),
        ({"sort": "-name", "size": 1}, 2),
    ):
        assert c.get("/api/students", params=params).json()["total"] == total
    assert c.get("/api/students", params={"page": 0}).status_code == 422
    assert c.get("/api/students/99999999999999999999").status_code == 422


def test_csv_export_cannot_carry_formulas(school, db):
    school.sam.student.guardian_name = '=HYPERLINK("http://x")'
    db.commit()
    text = school.login("root").get("/api/students/export").text
    row = next(r for r in csv.reader(io.StringIO(text)) if "Sam" in r)
    assert row[6].startswith("'=")


def upload(client, text, dry_run):
    return client.post(
        f"/api/students/import?dry_run={dry_run}", files={"file": ("s.csv", text.encode())}
    )


def test_import_checks_then_creates(school):
    c = school.login("root")
    header = "admission_number,first_name,date_of_birth,class,section,roll_number\n"
    bad = header + "S-sam,Dup,,,,\nN-1,Lee,2012-13-01,,,\nN-2,Kim,,Grade 9,Z,4\nN-3,Jo,,Grade 9,A,1"
    result = upload(c, bad, False).json()
    assert [p["line"] for p in result["problems"]] == [2, 3, 4, 5] and result["created"] == []
    assert c.get("/api/students").json()["total"] == 2
    good = header + "N-1,Lee,2012-10-01,grade 9,a,7\nN-2,Kim,,,,"
    assert upload(c, good, True).json()["valid"] == 2
    assert c.get("/api/students").json()["total"] == 2
    created = upload(c, good, False).json()["created"]
    assert [x["username"] for x in created] == ["n-1", "n-2"]
    assert c.get("/api/students", params={"section_id": school.a.id}).json()["total"] == 2
    assert "file" in upload(c, "nope\n1", True).json()["fields"]


def test_photo_is_reencoded_and_validated(school):
    c = school.login("sam")
    url = f"/api/photos/students/{school.sam.student_id}"
    raw = io.BytesIO()
    Image.new("RGBA", (900, 500), "red").save(raw, "PNG")
    assert c.put(url, files={"photo": ("a.png", raw.getvalue())}).status_code == 204
    photo = c.get(url)
    assert photo.headers["content-type"] == "image/jpeg"
    assert Image.open(io.BytesIO(photo.content)).size == (400, 400)
    bad = c.put(url, files={"photo": ("a.png", b"<svg onload=alert(1)>")})
    assert bad.status_code == 422
    other = f"/api/photos/students/{school.sue.student_id}"
    assert c.put(other, files={"photo": ("a.png", raw.getvalue())}).status_code == 404
    assert (
        school.login("pat").put(url, files={"photo": ("a.png", raw.getvalue())}).status_code == 403
    )


def test_parent_account_links_to_student(school):
    c = school.login("root")
    url = f"/api/students/{school.sue.student_id}/parents"
    r = c.post(url, json={"username": "pat", "first_name": "Pat"})
    assert r.json()["temporary_password"] is None
    assert school.login("pat").get(f"/api/students/{school.sue.student_id}").status_code == 200
    assert c.post(url, json={"username": "ann", "first_name": "A"}).status_code == 422
    assert c.delete(f"{url}/{school.pat.id}").status_code == 204
    assert school.login("pat").get(f"/api/students/{school.sue.student_id}").status_code == 404


def test_only_one_current_year(school, db):
    c = school.login("root")
    body = {
        "name": "Next", "start_date": "2027-01-01", "end_date": "2027-12-31", "is_current": True,
    }  # fmt: skip
    assert c.post("/api/years", json=body).status_code == 201
    current = [y["name"] for y in c.get("/api/years").json() if y["is_current"]]
    assert current == ["Next"]
    bad = c.post("/api/years", json=body | {"name": "Bad", "end_date": "2026-01-01"})
    assert bad.status_code == 422


def test_records_in_use_cannot_be_deleted(school):
    c = school.login("root")
    for path in (
        f"years/{school.year.id}", f"subjects/{school.maths.id}", f"sections/{school.a.id}",
        f"classrooms/{school.classroom.id}",
    ):  # fmt: skip
        r = c.delete(f"/api/{path}")
        assert r.status_code == 409, path
        assert "depend on it" in r.json()["detail"]


def test_enrolment_rules_and_promotion(school, db):
    c = school.login("root")
    kid = c.post("/api/students", json=NEW).json()["id"]
    body = {
        "student_id": kid, "year_id": school.year.id, "section_id": school.a.id, "roll_number": 1,
    }  # fmt: skip
    assert "roll_number" in c.post("/api/enrollments", json=body).json()["fields"]
    assert c.post("/api/enrollments", json=body | {"roll_number": 2}).status_code == 201
    again = c.post("/api/enrollments", json=body | {"roll_number": 3})
    assert "student_id" in again.json()["fields"]
    later = c.post(
        "/api/years", json={"name": "N", "start_date": "2027-01-01", "end_date": "2027-12-31"}
    ).json()["id"]
    move = {
        "from_year_id": school.year.id, "from_section_id": school.a.id,
        "to_year_id": later, "to_section_id": school.b.id,
    }  # fmt: skip
    assert c.post("/api/enrollments/promote", json=move).json() == {"promoted": 2}
    assert c.post("/api/enrollments/promote", json=move).json() == {"promoted": 0}


def test_class_subjects(school):
    c = school.login("root")
    url = f"/api/classrooms/{school.classroom.id}"
    body = {"name": "Grade 9", "subject_ids": [school.art.id], "class_teacher_id": school.ann.id}
    r = c.put(url, json=body).json()
    assert (r["subjects"], r["class_teacher"]) == (["Art"], "Ann Test")
    assert c.put(url, json=body | {"subject_ids": [999999]}).status_code == 422


# ---------------------------------------------------------------- attendance


def register(school, status="ABSENT", day=None):
    return {
        "year_id": school.year.id, "section_id": school.a.id, "date": str(day or today()),
        "rows": [{"enrollment_id": school.sam.id, "status": status}],
    }  # fmt: skip


def test_register(school):
    c = school.login("ann")
    params = {"year_id": school.year.id, "section_id": school.a.id}
    assert c.get("/api/attendance/register", params=params).json()["marked"] is False
    assert c.put("/api/attendance/register", json=register(school)).status_code == 200
    assert c.put("/api/attendance/register", json=register(school, "LATE")).status_code == 200
    data = c.get("/api/attendance/register", params=params).json()
    assert data["rows"][0]["status"] == "LATE"
    future = register(school, day=today() + timedelta(days=1))
    assert "date" in c.put("/api/attendance/register", json=future).json()["fields"]
    assert (
        school.login("bob").put("/api/attendance/register", json=register(school)).status_code
        == 403
    )
    foreign = register(school)
    foreign["rows"][0]["enrollment_id"] = school.sue.id
    assert c.put("/api/attendance/register", json=foreign).status_code == 409
    changes = school.login("root").get("/api/audit", params={"entity": "attendance"}).json()
    assert changes["total"] == 1


def test_percentage_counts_late_as_attended_and_leave_in_total(school, db):
    for back, status in enumerate(["PRESENT", "LATE", "LEAVE", "ABSENT"]):
        db.add(
            m.Attendance(
                enrollment_id=school.sam.id, date=today() - timedelta(days=back),
                status=m.AttendanceStatus(status),
            )
        )  # fmt: skip
    db.commit()
    data = school.login("sam").get(f"/api/students/{school.sam.student_id}/attendance").json()
    assert data["summary"]["percentage"] == 50.0
    params = {
        "year_id": school.year.id, "section_id": school.a.id, "month": f"{today():%Y-%m}",
    }  # fmt: skip
    c = school.login("ann")
    assert c.get("/api/attendance/month", params=params).json()["rows"][0]["days"]
    assert "Sam Test" in c.get("/api/attendance/month/export", params=params).text
    assert c.get("/api/attendance/month", params=params | {"month": "2026-13"}).status_code == 422


def test_leave_request_flow(school, db):
    school.classroom.class_teacher_id = school.ann.id
    db.commit()
    ann, pat = school.login("ann"), school.login("pat")
    ann.put("/api/attendance/register", json=register(school))
    body = {
        "student_id": school.sam.student_id, "start_date": str(today()),
        "end_date": str(today() + timedelta(days=1)), "reason": "Fever",
    }  # fmt: skip
    leave = pat.post("/api/leave", json=body)
    assert leave.status_code == 201
    assert "start_date" in pat.post("/api/leave", json=body).json()["fields"]
    assert (
        pat.post("/api/leave", json=body | {"student_id": school.sue.student_id}).status_code == 404
    )
    url = f"/api/leave/{leave.json()['id']}/decision"
    assert school.login("bob").post(url, json={"approve": True}).status_code == 404
    assert pat.post(url, json={"approve": True}).status_code == 403
    assert ann.post(url, json={"approve": True}).json()["status"] == "APPROVED"
    assert ann.post(url, json={"approve": False}).status_code == 409
    params = {"year_id": school.year.id, "section_id": school.a.id}
    row = ann.get("/api/attendance/register", params=params).json()["rows"][0]
    assert (row["status"], row["approved_leave"]) == ("LEAVE", True)


# ---------------------------------------------------------------- notices, timetable


def test_notice_audiences(school):
    c = school.login("root")
    base = {
        "title": "T", "description": "D", "publish_date": str(today()), "is_published": True,
    }  # fmt: skip
    for title, extra in (
        ("all", {}),
        ("staff", {"audience": "TEACHERS"}),
        ("kids", {"audience": "STUDENTS"}),
        ("class", {"audience": "CLASS", "classroom_id": school.classroom.id}),
        ("draft", {"is_published": False}),
        ("later", {"publish_date": str(today() + timedelta(days=2))}),
    ):
        assert c.post("/api/notices", json=base | {"title": title} | extra).status_code == 201
    assert c.post("/api/notices", json=base | {"audience": "CLASS"}).status_code == 422

    def titles(who):
        return {n["title"] for n in school.login(who).get("/api/notices").json()["items"]}

    assert titles("sam") == titles("pat") == {"all", "kids", "class"}
    assert titles("ann") == {"all", "staff", "class"}
    assert len(titles("root")) == 6


def test_teacher_notice_permission(school, db):
    body = {"title": "Mine", "description": "D", "publish_date": str(today())}
    ann = school.login("ann")
    assert ann.post("/api/notices", json=body).status_code == 403
    school.ann.user.can_publish_notices = True
    school.bob.user.can_publish_notices = True
    db.commit()
    mine = ann.post("/api/notices", json=body | {"is_published": True}).json()["id"]
    assert ann.put(f"/api/notices/{mine}", json=body | {"is_published": True}).status_code == 200
    assert school.login("bob").delete(f"/api/notices/{mine}").status_code == 403


def test_timetable_clashes(school):
    c = school.login("root")
    slot = {
        "year_id": school.year.id, "section_id": school.a.id, "subject_id": school.maths.id,
        "teacher_id": school.ann.id, "day": "MON", "start_time": "09:00", "end_time": "10:00",
    }  # fmt: skip
    first = c.post("/api/timetable", json=slot)
    assert first.status_code == 201
    same_class = slot | {"teacher_id": school.bob.id, "start_time": "09:30", "end_time": "10:30"}
    assert "start_time" in c.post("/api/timetable", json=same_class).json()["fields"]
    same_teacher = slot | {"section_id": school.b.id}
    assert "teacher_id" in c.post("/api/timetable", json=same_teacher).json()["fields"]
    after = slot | {"start_time": "10:00", "end_time": "11:00"}
    assert c.post("/api/timetable", json=after).status_code == 201
    assert c.post("/api/timetable", json=slot | {"end_time": "08:00"}).status_code == 422
    url = f"/api/timetable/{first.json()['id']}"
    assert c.put(url, json=slot | {"end_time": "09:50"}).status_code == 200
    assert len(school.login("ann").get("/api/timetable/mine").json()) == 2
    assert (
        len(school.login("sam").get(f"/api/students/{school.sam.student_id}/timetable").json()) == 2
    )


def test_audit_log_records_changes_without_secrets(school, db):
    c = school.login("root")
    c.post("/api/subjects", json={"name": "Music", "code": "MU"})
    c.post(f"/api/users/{school.sam.student.user_id}/reset-password")
    entries = db.scalars(select(m.AuditLog)).all()
    assert any(e.entity == "subjects" and e.actor_name == "Root Test" for e in entries)
    reset = [e for e in entries if "password_hash" in e.changes]
    assert reset and all(e.changes["password_hash"] == ["hidden", "hidden"] for e in reset)
    assert "$argon2" not in str([e.changes for e in entries])
