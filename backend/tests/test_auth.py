import base64
import hashlib

import pytest
from sqlalchemy import select

from app import models as m
from app.core import mail
from app.features.auth import security

from .conftest import PASSWORD


def test_login_session_and_logout(school):
    c = school.login("sam")
    assert c.get("/api/auth/me").json()["students"][0]["name"] == "Sam Test"
    cookie = c.cookies.get("session")
    c.post("/api/auth/logout")
    c.cookies.set("session", cookie)
    assert c.get("/api/auth/me").status_code == 401


def test_cookie_is_http_only_and_token_is_not_stored(school, db):
    r = school.anonymous().post("/api/auth/login", json={"username": "SAM", "password": PASSWORD})
    header = r.headers["set-cookie"]
    assert "HttpOnly" in header and "SameSite=lax" in header
    stored = db.scalars(select(m.AuthSession.token_hash)).all()
    assert r.cookies["session"] not in stored


@pytest.mark.parametrize("username", ["sam", "nobody"])
def test_bad_login_says_the_same_and_locks(school, username):
    c = school.anonymous()
    codes = []
    for _ in range(9):
        r = c.post("/api/auth/login", json={"username": username, "password": "wrong"})
        codes.append(r.status_code)
    assert codes == [401] * 8 + [429]
    good = c.post("/api/auth/login", json={"username": username, "password": PASSWORD})
    assert good.status_code == 429


def test_requests_without_the_app_header_are_refused(school):
    c = school.login("root")
    r = c.post("/api/subjects", json={"name": "X", "code": "X"}, headers={"X-Requested-With": ""})
    assert r.status_code == 403
    r = c.post(
        "/api/subjects", json={"name": "X", "code": "X"}, headers={"Sec-Fetch-Site": "cross-site"}
    )
    assert r.status_code == 403


def test_deactivating_ends_the_session(school):
    c, admin = school.login("sam"), school.login("root")
    url = f"/api/users/{school.sam.student.user_id}/active"
    assert admin.put(url, json={"is_active": False}).status_code == 200
    assert c.get("/api/auth/me").status_code == 401
    assert (
        admin.put(f"/api/users/{school.admin.id}/active", json={"is_active": False}).status_code
        == 400
    )


def test_changing_password_signs_out_other_devices(school):
    here, there = school.login("sam"), school.login("sam")
    bad = here.post(
        "/api/auth/change-password",
        json={"current_password": "nope", "new_password": "Fresh-paint-42"},
    )
    assert "current_password" in bad.json()["fields"]
    weak = here.post(
        "/api/auth/change-password", json={"current_password": PASSWORD, "new_password": "short"}
    )
    assert "new_password" in weak.json()["fields"]
    ok = here.post(
        "/api/auth/change-password",
        json={"current_password": PASSWORD, "new_password": "Fresh-paint-42"},
    )
    assert ok.status_code == 200
    assert here.get("/api/auth/me").status_code == 200
    assert there.get("/api/auth/me").status_code == 401


def test_temporary_password_must_be_changed(school):
    admin = school.login("root")
    r = admin.post(f"/api/users/{school.sam.student.user_id}/reset-password")
    temporary = r.json()["temporary_password"]
    c = school.anonymous()
    r = c.post("/api/auth/login", json={"username": "sam", "password": temporary})
    assert r.json()["must_change_password"]
    assert c.get("/api/dashboard").status_code == 403
    c.post(
        "/api/auth/change-password",
        json={"current_password": temporary, "new_password": "Fresh-paint-42"},
    )
    assert c.get("/api/dashboard").status_code == 200


def test_reset_link_works_once(school, monkeypatch):
    sent = []
    monkeypatch.setattr(mail, "send", lambda to, subject, body: sent.append((to, body)))
    c = school.anonymous()
    unknown = c.post("/api/auth/forgot-password", json={"email": "who@example.com"})
    known = c.post("/api/auth/forgot-password", json={"email": "SAM@example.com"})
    assert unknown.json() == known.json()
    assert [to for to, _ in sent] == ["sam@example.com"]
    token = sent[0][1].split("#")[1].split()[0]
    body = {"token": token, "new_password": "Fresh-paint-42"}
    assert c.post("/api/auth/reset-password", json=body).status_code == 204
    assert c.post("/api/auth/reset-password", json=body).status_code == 400


def test_old_django_password_still_works_and_is_upgraded(school, db):
    digest = hashlib.pbkdf2_hmac("sha256", b"legacy-pass-1", b"salt", 1000)
    user = school.sam.student.user
    user.password_hash = f"pbkdf2_sha256$1000$salt${base64.b64encode(digest).decode()}"
    db.commit()
    c = school.anonymous()
    r = c.post("/api/auth/login", json={"username": "sam", "password": "legacy-pass-1"})
    assert r.status_code == 200
    db.expire_all()
    assert db.get(m.User, user.id).password_hash.startswith("$argon2id$")
    assert security.verify_password("legacy-pass-1", db.get(m.User, user.id))


def test_security_headers_and_unknown_routes(school):
    c = school.anonymous()
    r = c.get("/api/nope")
    assert r.status_code == 404
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert r.headers["cache-control"] == "no-store"
    assert c.get("/api/health").json() == {"status": "ok"}
    assert c.get("/api/health", headers={"Host": "evil.example"}).status_code == 400
