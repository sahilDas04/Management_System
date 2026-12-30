from alembic import context

from app import models  # noqa: F401
from app.core.db import Base, engine

target_metadata = Base.metadata


def run_migrations_online() -> None:
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            # Two instances starting together must not migrate at the same time.
            connection.exec_driver_sql("SELECT pg_advisory_xact_lock(7100)")
            context.run_migrations()


if context.is_offline_mode():
    raise SystemExit("Offline migrations are not supported.")
run_migrations_online()
