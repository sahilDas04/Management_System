"""One-time import from the old Django database (SQLite file or PostgreSQL)."""

from io import BytesIO
from pathlib import Path

from sqlalchemy import MetaData, Table, create_engine, func, insert, inspect, select, text
from sqlalchemy.orm import Session
from starlette.datastructures import UploadFile

from .. import models as m
from ..core.db import Base
from ..core.errors import Problem
from ..shared.files import store_photo


class ImportRefused(Exception):
    pass


def import_django(db: Session, source: str, media: Path | None = None) -> dict[str, int]:
    """Copy everything, keeping ids and passwords. All or nothing; the source is only read."""
    if db.scalar(select(func.count()).select_from(m.User)):
        raise ImportRefused("This database already has accounts. Import into an empty one.")
    path = Path(source)
    if path.is_file():
        url = f"sqlite:///file:{path.resolve().as_posix()}?mode=ro&uri=true"
    else:
        url = source
        for prefix in ("postgres://", "postgresql://"):
            if source.startswith(prefix):
                url = "postgresql+psycopg://" + source.removeprefix(prefix)
        if "://" not in url:
            raise ImportRefused(f"{source} does not exist.")

    db.info["no_audit"] = True
    engine = create_engine(url)
    counts: dict[str, int] = {}
    try:
        with engine.connect() as old:
            if not inspect(old).has_table("accounts_user"):
                raise ImportRefused("That is not the old student management database.")
            meta = MetaData()

            def rows(name: str):
                table = Table(name, meta, autoload_with=old, resolve_fks=False)
                order = [table.c.id] if "id" in table.c else []
                return old.execute(select(table).order_by(*order)).mappings().all()

            def put(model, records: list[dict]) -> None:
                table = getattr(model, "__table__", model)
                if records:
                    db.execute(insert(table), records)
                counts[table.name] = len(records)

            def keep(name: str, model, *columns: str, **renamed: str) -> None:
                """Copy columns as they are; renamed maps new column names to old ones."""
                put(
                    model,
                    [
                        {"id": r["id"]}
                        | {c: r[c] for c in columns}
                        | {new: r[prior] for new, prior in renamed.items()}
                        for r in rows(name)
                    ],
                )

            def photo(relative: str | None) -> int | None:
                if not relative or not media:
                    return None
                file = (media / relative).resolve()
                if not file.is_relative_to(media.resolve()) or not file.is_file():
                    counts["photos_missing"] = counts.get("photos_missing", 0) + 1
                    return None

                try:
                    upload = UploadFile(BytesIO(file.read_bytes()), filename=file.name)
                    return store_photo(db, upload).id
                except Problem:
                    counts["photos_missing"] = counts.get("photos_missing", 0) + 1
                    return None

            put(
                m.User,
                [
                    {k: u[k] for k in (
                        "id", "username", "first_name", "last_name", "email", "phone",
                        "is_active", "can_publish_notices", "last_login",
                    )}
                    | {
                        "role": "ADMIN" if u["is_superuser"] else u["role"],
                        "password_hash": u["password"],
                        "must_change_password": False,
                        "created_at": u["date_joined"],
                    }
                    for u in rows("accounts_user")
                ],
            )  # fmt: skip
            put(
                m.Student,
                [
                    {k: s[k] for k in (
                        "id", "user_id", "admission_number", "date_of_birth", "address",
                        "guardian_name", "guardian_phone", "admission_date", "created_at",
                    )}
                    | {"photo_id": photo(s["photo"])}
                    for s in rows("students_studentprofile")
                ],
            )  # fmt: skip
            put(
                m.Teacher,
                [
                    {k: t[k] for k in (
                        "id", "user_id", "employee_id", "qualification", "joining_date",
                        "address", "created_at",
                    )}
                    | {"photo_id": photo(t["photo"])}
                    for t in rows("teachers_teacherprofile")
                ],
            )  # fmt: skip

            year = {"year_id": "academic_year_id"}
            keep("academics_academicyear", m.AcademicYear,
                 "name", "start_date", "end_date", "is_current")  # fmt: skip
            keep("academics_subject", m.Subject, "name", "code")
            keep("academics_classroom", m.Classroom, "name", "class_teacher_id")
            put(
                m.classroom_subjects,
                [
                    {k: r[k] for k in ("classroom_id", "subject_id")}
                    for r in rows("academics_classroom_subjects")
                ],
            )
            keep("academics_section", m.Section, "classroom_id", "name")
            keep("academics_enrollment", m.Enrollment,
                 "student_id", "section_id", "roll_number", "created_at", **year)  # fmt: skip
            keep("academics_teachingassignment", m.TeachingAssignment,
                 "teacher_id", "section_id", "subject_id", **year)  # fmt: skip
            keep("attendance_attendance", m.Attendance,
                 "enrollment_id", "date", "status", "remarks", "marked_by_id")  # fmt: skip
            keep("examinations_gradescale", m.GradeScale,
                 "name", "min_percentage", "max_percentage", "grade", "grade_point")  # fmt: skip
            keep("examinations_exam", m.Exam,
                 "name", "start_date", "end_date", "is_published", **year)  # fmt: skip
            keep("examinations_examsubject", m.ExamSubject,
                 "exam_id", "section_id", "subject_id", "max_marks", "pass_marks")  # fmt: skip
            keep("examinations_mark", m.Mark,
                 "exam_subject_id", "enrollment_id", "marks_obtained", "is_absent")  # fmt: skip
            keep("fees_feetype", m.FeeType, "name", "description")
            keep("fees_feestructure", m.FeeStructure,
                 "fee_type_id", "classroom_id", "amount", "due_date", "late_fee_amount",
                 "late_fee_after_days", **year)  # fmt: skip
            keep("fees_studentfee", m.StudentFee,
                 "enrollment_id", "fee_structure_id", "amount_due", "due_date",
                 "created_at")  # fmt: skip
            keep("fees_payment", m.Payment,
                 "student_fee_id", "amount", "payment_date", "method", "reference",
                 "receipt_number", "notes", "received_by_id", "created_at")  # fmt: skip
            keep("notices_notice", m.Notice,
                 "title", "description", "publish_date", "expiry_date", "audience",
                 "classroom_id", "is_published", "author_id", "created_at")  # fmt: skip
            keep("timetable_timetableentry", m.TimetableEntry,
                 "section_id", "subject_id", "teacher_id", "day", "start_time", "end_time",
                 **year)  # fmt: skip

        # Ids were copied, so move each counter past the highest one in use.
        for table in Base.metadata.sorted_tables:
            if "id" in table.c:
                db.execute(
                    text(
                        f"SELECT setval(pg_get_serial_sequence('{table.name}', 'id'), "  # noqa: S608
                        f"GREATEST((SELECT MAX(id) FROM {table.name}), 1), "
                        f"EXISTS (SELECT 1 FROM {table.name}))"
                    )
                )
        db.commit()
    finally:
        engine.dispose()
        db.info.pop("no_audit", None)
    return counts
