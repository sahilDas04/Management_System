import base64
import hashlib
import hmac
import secrets
from datetime import timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ...core.clock import now
from ...core.config import get_settings
from .models import AuthSession, LoginFailure, User

_hasher = PasswordHasher()
# Verified against when the username is unknown, so both cases take equally long.
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))

COMMON_PASSWORDS = {
    "password", "password1", "password12", "password123", "password1234", "passw0rd",
    "1234567890", "12345678910", "qwertyuiop", "qwerty12345", "qwerty123456", "iloveyou12",
    "administrator", "welcome123", "welcome1234", "letmein123", "letmein1234", "changeme123",
    "student123", "student1234", "teacher123", "teacher1234", "school1234", "admin12345",
    "abcdefghij", "1q2w3e4r5t", "q1w2e3r4t5", "football123", "sunshine123", "princess123",
}  # fmt: skip


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def _verify_django_pbkdf2(password: str, encoded: str) -> bool:
    """Accept hashes carried over from the old Django site."""
    try:
        _, iterations, salt, digest = encoded.split("$")
        derived = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(iterations))
    except ValueError:
        return False
    return hmac.compare_digest(base64.b64encode(derived).decode(), digest)


def verify_password(password: str, user: User | None) -> bool:
    encoded = user.password_hash if user else _DUMMY_HASH
    if encoded.startswith("pbkdf2_sha256$"):
        return _verify_django_pbkdf2(password, encoded)
    try:
        return _hasher.verify(encoded, password) and user is not None
    except (VerificationError, InvalidHashError):
        return False


def needs_rehash(encoded: str) -> bool:
    return encoded.startswith("pbkdf2_") or _hasher.check_needs_rehash(encoded)


def password_problem(password: str, user: User | None = None) -> str | None:
    if len(password) < 10:
        return "Use at least 10 characters."
    if password.isdigit():
        return "Use more than just numbers."
    if password.lower() in COMMON_PASSWORDS:
        return "That password is too easy to guess."
    if user:
        parts = [user.username, user.first_name, user.last_name, user.email.split("@")[0]]
        if any(len(p) >= 4 and p.lower() in password.lower() for p in parts):
            return "Do not include your name or username."
    return None


def temporary_password() -> str:
    # No characters that are easily confused when read from paper.
    alphabet = "abcdefghjkmnpqrstuvwxyz23456789"
    return "-".join("".join(secrets.choice(alphabet) for _ in range(4)) for _ in range(3))


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(db: Session, user: User) -> str:
    db.execute(delete(AuthSession).where(AuthSession.expires_at < now()))
    token = secrets.token_urlsafe(32)
    db.add(
        AuthSession(
            token_hash=hash_token(token),
            user_id=user.id,
            expires_at=now() + timedelta(hours=get_settings().session_hours),
        )
    )
    return token


def end_sessions(db: Session, user_id: int, keep: str | None = None) -> None:
    query = delete(AuthSession).where(AuthSession.user_id == user_id)
    if keep:
        query = query.where(AuthSession.token_hash != hash_token(keep))
    db.execute(query)


def too_many_failures(db: Session, keys: dict[str, int]) -> bool:
    since = now() - timedelta(minutes=get_settings().login_window_minutes)
    rows = db.execute(
        select(LoginFailure.key, func.count())
        .where(LoginFailure.key.in_(keys), LoginFailure.at > since)
        .group_by(LoginFailure.key)
    )
    return any(count >= keys[key] for key, count in rows)


def record_failure(db: Session, keys: list[str]) -> None:
    db.execute(delete(LoginFailure).where(LoginFailure.at < now() - timedelta(days=1)))
    db.add_all(LoginFailure(key=key) for key in keys)
