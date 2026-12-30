"""Maintenance commands: python -m app.cli --help"""

import argparse
import getpass
import os
import sys
from pathlib import Path

from sqlalchemy import func, select

from .core.config import get_settings
from .core.db import SessionLocal
from .features.auth.security import hash_password, password_problem
from .models import Role, User
from .scripts.legacy import ImportRefused, import_django
from .shared import audit  # noqa: F401


def create_admin(args) -> int:
    username = args.username or os.environ.get("ADMIN_USERNAME")
    password = os.environ.get("ADMIN_PASSWORD")
    if args.if_missing:
        with SessionLocal() as db:
            exists = db.scalar(
                select(func.count()).select_from(User).where(User.role == Role.ADMIN)
            )
        if exists:
            return 0
        if not username or not password:
            print("No admin yet. Set ADMIN_USERNAME and ADMIN_PASSWORD to create one.")
            return 0
    username = username or input("Username: ").strip()
    if not password:
        password = getpass.getpass("Password: ")
        if password != getpass.getpass("Password again: "):
            print("The passwords do not match.")
            return 1
    user = User(
        username=username, first_name=args.first_name, last_name="", email=args.email,
        phone="", role=Role.ADMIN,
    )  # fmt: skip
    if problem := password_problem(password, user):
        print(problem)
        return 1
    user.password_hash = hash_password(password)
    with SessionLocal() as db:
        if db.scalar(select(User).where(func.lower(User.username) == username.lower())):
            print("That username is already in use.")
            return 1
        db.add(user)
        db.commit()
    print(f"Created admin {username}.")
    return 0


def import_old(args) -> int:
    with SessionLocal() as db:
        try:
            counts = import_django(db, args.source, Path(args.media) if args.media else None)
        except ImportRefused as error:
            print(error)
            return 1
    for name, count in counts.items():
        print(f"{count:>7}  {name}")
    return 0


def seed(_args) -> int:
    from .scripts.seed import seed_demo

    if get_settings().is_production:
        print("Demo data is not available in production.")
        return 1
    with SessionLocal() as db:
        print(seed_demo(db))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(required=True)

    admin = commands.add_parser("create-admin", help="create an administrator account")
    admin.add_argument("--username")
    admin.add_argument("--first-name", default="Admin")
    admin.add_argument("--email", default="")
    admin.add_argument("--if-missing", action="store_true", help="do nothing if one exists")
    admin.set_defaults(run=create_admin)

    old = commands.add_parser("import-django", help="copy data from the old Django site")
    old.add_argument("source", help="path to db.sqlite3, or a postgres:// address")
    old.add_argument("--media", help="the old media folder, to bring photos across")
    old.set_defaults(run=import_old)

    demo = commands.add_parser("seed-demo", help="fill a development database with sample data")
    demo.set_defaults(run=seed)

    args = parser.parse_args()
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
