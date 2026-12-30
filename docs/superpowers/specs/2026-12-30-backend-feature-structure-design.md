# Backend: feature-based structure

Approved 2026-12-30.

**Goal:** everything about one feature lives in one folder. **Non-goals:** changing URLs, responses,
tables, business rules or start commands.

## Layout

- `app/main.py`, `app/cli.py`: entry points, unchanged commands. `app/models.py`: imports every
  feature's tables, for Alembic and scripts.
- `app/core/`: config, db, errors, mail, clock, column helpers, base schema types, lookups and paging.
- `app/shared/`: CRUD routes, stored files, change history, short references to people and classes.
- `app/features/<name>/`: `router.py`, `schemas.py`, `models.py`, `service.py`, each only if needed.
  Features: auth, people, academics, attendance, exams, fees, homework, conduct, library, timetable,
  calendar, notices, dashboard.
- `app/features/people/access.py`: the scopes that decide who may see which student.
- `app/scripts/`: demo data and the old Django import.

Rules: features never import another feature's router. Circular references between tables use string
names with `TYPE_CHECKING` imports.

## Approaches considered

1. **Feature folders (chosen):** related code together, few extra files.
2. Full DDD layers with repositories: mostly pass-through code at this size.
3. Splitting routers only: leaves the shared `models.py` and `schemas.py` as they are.

## Steps

1. Record the API description, table definitions and test results.
2. Move code unchanged; regenerate imports.
3. Update tests, tool settings and docs.
4. Compare with the record; run pytest, ruff, `alembic check`, and the start commands.
