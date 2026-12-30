from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response
from sqlalchemy import delete, func, select

from ...core import mail
from ...core.clock import now
from ...core.config import get_settings
from ...core.db import DB
from ...core.errors import Problem, invalid
from ...shared.refs import enrollment_ref, student_ref
from ..people.access import own_student_ids
from ..people.models import Student
from ..people.service import account
from . import security
from .deps import CurrentUser, cookie_name, session_user
from .models import AuthSession, PasswordReset, Role, User
from .schemas import ChangePasswordIn, ForgotIn, LoginIn, ResetIn

router = APIRouter(prefix="/auth", tags=["auth"])
SignedIn = Annotated[User, Depends(session_user)]


def client_ip(request: Request) -> str:
    header = get_settings().client_ip_header
    if header and (value := request.headers.get(header)):
        return value.strip()[:64]
    return request.client.host if request.client else "unknown"


def set_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        cookie_name(),
        token,
        max_age=get_settings().session_hours * 3600,
        httponly=True,
        secure=get_settings().is_production,
        samesite="lax",
        path="/",
    )


def clear_cookie(response: Response) -> None:
    response.delete_cookie(
        cookie_name(), path="/", httponly=True, secure=get_settings().is_production, samesite="lax"
    )


def profile(db, user: User) -> dict:
    students = []
    if user.role in (Role.STUDENT, Role.PARENT):
        for s in db.scalars(
            select(Student).where(Student.id.in_(own_student_ids(user))).order_by(Student.id)
        ):
            current = s.current_enrollment
            students.append(
                student_ref(s) | {"enrollment": enrollment_ref(current) if current else None}
            )
    return account(user) | {
        "must_change_password": user.must_change_password,
        "can_publish_notices": user.role == Role.ADMIN
        or (user.role == Role.TEACHER and user.can_publish_notices),
        "teacher_id": user.teacher.id if user.teacher else None,
        "students": students,
    }


@router.get("/site")
def site():
    settings = get_settings()
    return {
        "school_name": settings.school_name,
        "currency": settings.currency,
        "timezone": settings.school_timezone,
    }


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: DB):
    username, ip = body.username.strip(), client_ip(request)
    settings = get_settings()
    limits = {
        f"user:{username.lower()}|{ip}": settings.login_max_failures,
        f"user:{username.lower()}": settings.login_max_failures * 6,
        f"ip:{ip}": settings.login_max_failures * 6,
    }
    if security.too_many_failures(db, limits):
        raise Problem(
            f"Too many attempts. Wait {settings.login_window_minutes} minutes and try again.", 429
        )
    user = db.scalar(select(User).where(func.lower(User.username) == username.lower()))
    if not security.verify_password(body.password, user) or not user.is_active:
        security.record_failure(db, list(limits))
        db.commit()
        raise Problem("That username and password do not match an active account.", 401)
    db.info["actor_id"], db.info["actor_name"] = user.id, user.full_name
    if security.needs_rehash(user.password_hash):
        user.password_hash = security.hash_password(body.password)
    user.last_login = now()
    set_cookie(response, security.start_session(db, user))
    db.commit()
    return profile(db, user)


@router.get("/me")
def me(user: SignedIn, db: DB):
    return profile(db, user)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: DB):
    if token := request.cookies.get(cookie_name()):
        db.execute(delete(AuthSession).where(AuthSession.token_hash == security.hash_token(token)))
        db.commit()
    clear_cookie(response)


@router.post("/logout-others", status_code=204)
def logout_others(request: Request, user: CurrentUser, db: DB):
    security.end_sessions(db, user.id, keep=request.cookies[cookie_name()])
    db.commit()


@router.post("/change-password")
def change_password(
    body: ChangePasswordIn, request: Request, response: Response, user: SignedIn, db: DB
):
    keys = {f"change:{user.id}": get_settings().login_max_failures}
    if security.too_many_failures(db, keys):
        raise Problem("Too many attempts. Wait a while and try again.", 429)
    if not security.verify_password(body.current_password, user):
        security.record_failure(db, list(keys))
        db.commit()
        raise invalid(current_password="That is not your current password.")  # noqa: S106
    if body.current_password == body.new_password:
        raise invalid(new_password="Choose a password you are not already using.")  # noqa: S106
    if problem := security.password_problem(body.new_password, user):
        raise invalid(new_password=problem)
    user.password_hash = security.hash_password(body.new_password)
    user.must_change_password = False
    security.end_sessions(db, user.id)
    set_cookie(response, security.start_session(db, user))
    db.commit()
    return profile(db, user)


@router.post("/forgot-password", status_code=202)
def forgot_password(body: ForgotIn, request: Request, tasks: BackgroundTasks, db: DB):
    keys = {f"forgot:{body.email.lower()}": 3, f"forgot-ip:{client_ip(request)}": 20}
    if not security.too_many_failures(db, keys):
        security.record_failure(db, list(keys))
        settings = get_settings()
        users = db.scalars(
            select(User).where(func.lower(User.email) == body.email.lower(), User.is_active)
        )
        for user in users:
            token = security.secrets.token_urlsafe(32)
            db.add(
                PasswordReset(
                    token_hash=security.hash_token(token),
                    user_id=user.id,
                    expires_at=now() + timedelta(hours=1),
                )
            )
            tasks.add_task(
                mail.send,
                user.email,
                f"Reset your {settings.school_name} password",
                f"Hello {user.full_name},\n\nOpen this link within one hour to choose a new "
                f"password for the account {user.username}:\n\n"
                f"{settings.public_url.rstrip('/')}/reset-password#{token}\n\n"
                "If you did not ask for this, ignore this email.",
            )
        db.commit()
    # The same answer either way, so this cannot be used to discover accounts.
    return {"detail": "If that address belongs to an account, a reset link is on its way."}


@router.post("/reset-password", status_code=204)
def reset_password(body: ResetIn, db: DB):
    db.execute(delete(PasswordReset).where(PasswordReset.expires_at < now()))
    reset = db.get(PasswordReset, security.hash_token(body.token), with_for_update=True)
    user = db.get(User, reset.user_id) if reset else None
    if not user or not user.is_active:
        raise Problem("This reset link has expired. Request a new one.")
    if problem := security.password_problem(body.new_password, user):
        raise invalid(new_password=problem)
    db.info["actor_id"], db.info["actor_name"] = user.id, user.full_name
    user.password_hash = security.hash_password(body.new_password)
    user.must_change_password = False
    db.execute(delete(PasswordReset).where(PasswordReset.user_id == user.id))
    security.end_sessions(db, user.id)
    db.commit()
