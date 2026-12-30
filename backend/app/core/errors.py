import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError, IntegrityError, OperationalError
from starlette.exceptions import HTTPException

log = logging.getLogger("sms")


class Problem(Exception):
    def __init__(self, detail: str, status: int = 400, **fields: str):
        self.detail, self.status, self.fields = detail, status, fields


def invalid(**fields: str) -> Problem:
    return Problem("Check the highlighted fields.", 422, **fields)


def not_found(what: str = "Record") -> Problem:
    return Problem(f"{what} not found.", 404)


def forbidden(detail: str = "You do not have access to this.") -> Problem:
    return Problem(detail, 403)


UNIQUE = {
    "uq_users_username_lower": ("username", "This username is already in use."),
    "uq_students_admission_lower": (
        "admission_number", "This admission number is already in use."),
    "uq_teachers_employee_lower": ("employee_id", "This employee ID is already in use."),
    "uq_section_name": ("name", "This class already has a section with that name."),
    "uq_enrollment_student_year": (
        "student_id", "This student is already enrolled for that year."),
    "uq_enrollment_roll": ("roll_number", "That roll number is taken in this section."),
    "uq_teaching_assignment": ("subject_id", "This teacher already has that assignment."),
    "uq_exam_name_year": ("name", "An exam with this name already exists for that year."),
    "uq_exam_subject": ("subject_id", "This subject is already on the exam for that section."),
    "uq_fee_structure": ("fee_type_id", "This class already has that fee for the year."),
    "uq_open_loan": ("student_id", "This student already has a copy of this book."),
    "uq_one_current_year": ("is_current", "Another year was just made current. Try again."),
}  # fmt: skip


def _json(status: int, detail: str, fields: dict | None = None) -> JSONResponse:
    return JSONResponse({"detail": detail, "fields": fields or {}}, status)


def _integrity(_: Request, exc: IntegrityError) -> JSONResponse:
    diag = getattr(exc.orig, "diag", None)
    code = getattr(exc.orig, "sqlstate", "")
    name = getattr(diag, "constraint_name", "") or ""
    if code == "23505":
        if name in UNIQUE:
            field, message = UNIQUE[name]
            return _json(409, message, {field: message})
        column = name.removeprefix(f"{diag.table_name}_").removesuffix("_key") if diag else ""
        message = "This value is already in use."
        return _json(409, message, {column: message} if column else None)
    # PostgreSQL 18 reports a blocked delete as 23001; earlier versions use 23503.
    if code == "23001" or (code == "23503" and "still referenced" in str(exc.orig)):
        return _json(409, "This cannot be deleted because other records depend on it.")
    if code == "23503":
        return _json(422, "A selected record no longer exists. Refresh and try again.")
    log.warning("integrity error %s on %s", code, name)
    return _json(422, "Those values are not allowed together. Check them and try again.")


def install(app: FastAPI) -> None:
    @app.exception_handler(Problem)
    def problem(_: Request, exc: Problem):
        return _json(exc.status, exc.detail, exc.fields)

    @app.exception_handler(HTTPException)
    def http(_: Request, exc: HTTPException):
        response = _json(exc.status_code, str(exc.detail))
        response.headers.update(exc.headers or {})
        return response

    @app.exception_handler(RequestValidationError)
    def validation(_: Request, exc: RequestValidationError):
        fields = {}
        for error in exc.errors():
            path = [str(p) for p in error["loc"] if p not in ("body", "query", "path")]
            message = error["msg"].removeprefix("Value error, ")
            fields.setdefault(".".join(path) or "form", message)
        return _json(422, "Check the highlighted fields.", fields)

    app.add_exception_handler(IntegrityError, _integrity)

    @app.exception_handler(DataError)
    def data(_: Request, exc: DataError):
        return _json(422, "One of the values is out of range.")

    @app.exception_handler(OperationalError)
    def operational(_: Request, exc: OperationalError):
        log.error("database unavailable: %s", exc.orig)
        return _json(503, "The database is not responding. Try again in a moment.")
