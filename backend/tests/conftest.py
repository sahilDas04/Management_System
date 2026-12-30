"""Every test runs inside a transaction that is rolled back, on a migrated test database."""

import os
from datetime import date

import pytest
from sqlalchemy import create_engine, make_url, text

from app.core.config import Settings

_settings = Settings()
if not _settings.test_database_url:
    raise RuntimeError("Set TEST_DATABASE_URL to an empty database for the tests.")
# Workers inherit DATABASE_URL from the parent process, which has already passed this check.
_worker = os.environ.get("PYTEST_XDIST_WORKER", "")
if not _worker and _settings.test_database_url == _settings.database_url:
    raise RuntimeError("TEST_DATABASE_URL must not be the real database.")
_base_url = make_url(_settings.test_database_url)
# Parallel workers (pytest -n 4) each get a database of their own.
_url = _base_url.set(database=f"{_base_url.database}_{_worker}") if _worker else _base_url
os.environ["DATABASE_URL"] = _url.render_as_string(hide_password=False)
os.environ["ENVIRONMENT"] = "test"

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from argon2 import PasswordHasher  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app import models as m  # noqa: E402
from app.core.clock import today  # noqa: E402
from app.core.config import BACKEND_DIR  # noqa: E402
from app.core.db import engine, get_db  # noqa: E402
from app.features.auth import security  # noqa: E402
from app.main import app, settings  # noqa: E402

security._hasher = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)
security._DUMMY_HASH = security._hasher.hash("x")
PASSWORD = "Correct-horse-9"
HEADERS = {"X-Requested-With": "sms"}


@pytest.fixture(scope="session", autouse=True)
def schema():
    if _worker:
        server = create_engine(_base_url, isolation_level="AUTOCOMMIT")
        with server.connect() as connection:
            known = text("SELECT 1 FROM pg_database WHERE datname = :name")
            if not connection.scalar(known, {"name": _url.database}):
                connection.exec_driver_sql(f'CREATE DATABASE "{_url.database}"')
        server.dispose()
    with engine.begin() as connection:
        connection.exec_driver_sql("DROP SCHEMA public CASCADE; CREATE SCHEMA public")
    command.upgrade(Config(BACKEND_DIR / "alembic.ini"), "head")


@pytest.fixture
def connection():
    with engine.connect() as connection:
        transaction = connection.begin()
        yield connection
        transaction.rollback()


@pytest.fixture
def db(connection):
    with Session(
        connection, join_transaction_mode="create_savepoint", expire_on_commit=False
    ) as session:
        yield session


@pytest.fixture
def client(connection):
    def override():
        with Session(
            connection, join_transaction_mode="create_savepoint", expire_on_commit=False
        ) as session:
            yield session

    app.dependency_overrides[get_db] = override
    host = settings.hosts[0]
    yield lambda: TestClient(app, base_url=f"http://{host}", headers=HEADERS)
    app.dependency_overrides.clear()


class School:
    """Two sections; teacher 'ann' has 9A maths, 'bob' has 9B maths."""

    def __init__(self, db, client):
        self.db, self._client = db, client
        self.year = m.AcademicYear(
            name="Now", start_date=date(today().year, 1, 1), end_date=date(today().year, 12, 31),
            is_current=True,
        )  # fmt: skip
        self.maths = m.Subject(name="Maths", code="M")
        self.art = m.Subject(name="Art", code="A")
        self.classroom = m.Classroom(name="Grade 9", subjects=[self.maths, self.art])
        self.a = m.Section(classroom=self.classroom, name="A")
        self.b = m.Section(classroom=self.classroom, name="B")
        db.add_all([self.year, self.maths, self.art, self.classroom, self.a, self.b])
        self.admin = self.user("root", m.Role.ADMIN)
        self.ann, self.bob = self.teacher("ann"), self.teacher("bob")
        self.sam, self.sue = self.student("sam", self.a, 1), self.student("sue", self.b, 1)
        self.pat = self.user("pat", m.Role.PARENT)
        self.pat.children = [self.sam.student]
        db.flush()
        for teacher, section in ((self.ann, self.a), (self.bob, self.b)):
            db.add(
                m.TeachingAssignment(
                    teacher_id=teacher.id, year_id=self.year.id, section_id=section.id,
                    subject_id=self.maths.id,
                )
            )  # fmt: skip
        db.commit()

    def user(self, username, role):
        user = m.User(
            username=username, first_name=username.title(), last_name="Test", role=role,
            email=f"{username}@example.com", password_hash=security.hash_password(PASSWORD),
        )  # fmt: skip
        self.db.add(user)
        return user

    def teacher(self, name):
        teacher = m.Teacher(
            user=self.user(name, m.Role.TEACHER), employee_id=f"E-{name}", joining_date=today()
        )
        self.db.add(teacher)
        return teacher

    def student(self, name, section, roll):
        student = m.Student(
            user=self.user(name, m.Role.STUDENT), admission_number=f"S-{name}",
            admission_date=today(),
        )  # fmt: skip
        enrollment = m.Enrollment(
            student=student, year=self.year, section=section, roll_number=roll
        )
        self.db.add_all([student, enrollment])
        return enrollment

    def login(self, username) -> TestClient:
        client = self._client()
        response = client.post("/api/auth/login", json={"username": username, "password": PASSWORD})
        assert response.status_code == 200, response.text
        return client

    def anonymous(self) -> TestClient:
        return self._client()

    def exam(self, published=True):
        exam = m.Exam(
            name="Final", year_id=self.year.id, start_date=today(), end_date=today(),
            is_published=published,
        )  # fmt: skip
        self.db.add(exam)
        self.db.flush()
        papers = [
            m.ExamSubject(
                exam_id=exam.id, section_id=s.id, subject_id=self.maths.id, max_marks=50,
                pass_marks=20,
            )
            for s in (self.a, self.b)
        ]  # fmt: skip
        self.db.add_all(papers)
        self.db.commit()
        return exam, papers

    def fee(self, enrollment, amount=100, due=None):
        fee_type = m.FeeType(name=f"Fee {enrollment.id} {amount}")
        structure = m.FeeStructure(
            fee_type=fee_type, year=self.year, classroom=self.classroom, amount=amount,
            due_date=due or today(), late_fee_amount=0, late_fee_after_days=0,
        )  # fmt: skip
        fee = m.StudentFee(
            enrollment=enrollment, structure=structure, amount_due=amount, due_date=due or today()
        )
        self.db.add_all([fee_type, structure, fee])
        self.db.commit()
        return fee


@pytest.fixture
def school(db, client):
    return School(db, client)
