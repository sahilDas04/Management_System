#!/bin/sh
# Starts the site in production: update the tables, make the first admin, serve.
set -e
alembic upgrade head
python -m app.cli create-admin --if-missing
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --no-server-header
