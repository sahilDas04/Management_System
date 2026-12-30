"""Who is signed in, and which roles a route accepts."""

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import select

from ...core.clock import now
from ...core.config import get_settings
from ...core.db import DB
from ...core.errors import Problem, forbidden
from .models import AuthSession, Role, User
from .security import hash_token


def cookie_name() -> str:
    # The __Host- prefix makes browsers refuse the cookie from any other host.
    return "__Host-session" if get_settings().is_production else "session"


def session_user(request: Request, db: DB) -> User:
    token = request.cookies.get(cookie_name())
    user = None
    if token:
        user = db.scalar(
            select(User)
            .join(AuthSession, AuthSession.user_id == User.id)
            .where(
                AuthSession.token_hash == hash_token(token),
                AuthSession.expires_at > now(),
                User.is_active,
            )
        )
    if not user:
        raise Problem("Sign in to continue.", 401)
    db.info["actor_id"], db.info["actor_name"] = user.id, user.full_name
    return user


def current_user(user: Annotated[User, Depends(session_user)]) -> User:
    if user.must_change_password:
        raise Problem("Choose a new password before continuing.", 403, password="change_required")  # noqa: S106
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def require(*roles: Role):
    def check(user: CurrentUser) -> User:
        if user.role not in roles:
            raise forbidden()
        return user

    return check


Admin = Annotated[User, Depends(require(Role.ADMIN))]
Staff = Annotated[User, Depends(require(Role.ADMIN, Role.TEACHER))]
Family = Annotated[User, Depends(require(Role.STUDENT, Role.PARENT))]
