# CLAUDE.md

## Project

Student Management System: FastAPI + PostgreSQL API in `backend/`, React app in `frontend/`. In production FastAPI also serves the built app. Roles: `ADMIN`, `TEACHER`, `STUDENT`, `PARENT`.

Stack: Python 3.14, FastAPI, SQLAlchemy 2.1, Alembic, psycopg 3, PostgreSQL; React 19, TypeScript, Vite, Tailwind 4, shadcn/ui, TanStack Query, React Router.

## Commands

Backend, from `backend/` (managed by `uv`, venv in `backend/.venv`):

```powershell
.\scripts\dev-db.ps1                       # start the private dev database (port 5433)
uv run uvicorn app.main:app --reload       # API on :8000
uv run alembic upgrade head
uv run alembic revision --autogenerate -m "what changed"
uv run pytest -n 4
uv run ruff check .
uv run ruff format .
uv run python -m app.cli create-admin | seed-demo | import-django <source>
```

Frontend, from `frontend/`:

```powershell
npm run dev        # :5173, proxies /api to :8000
npx tsc -b
npm run lint
npm run build      # FastAPI serves dist/ if it exists when it starts
```

Demo accounts (after `seed-demo`): `admin/admin12345`, `teacher1/teacher12345`, `student1/student12345`, `parent1/parent12345`.

## Architecture

The backend is grouped by feature:

- `app/features/<name>/`: `router.py` (endpoints), `schemas.py` (request bodies), `models.py` (tables), `service.py` (rules, queries and anything other features use), each only if needed. Features: `auth`, `people`, `academics`, `attendance` (with leave), `exams`, `fees`, `homework`, `conduct`, `library`, `timetable`, `calendar`, `notices`, `dashboard` (overview, search, history). Never import another feature's router.
- `app/core/`: config, database, mail, clock, column helpers, base schema types, lookups and paging. `app/shared/`: `crud.py`, `files.py`, `audit.py`, `refs.py`.
- `app/models.py`: imports every feature's tables for Alembic and scripts. Add new tables here. Tables that refer to each other across features use string names with `TYPE_CHECKING` imports.
- New features: include the router in `app/main.py`.
- `app/features/auth/deps.py`: current user and role requirements. `app/features/people/access.py`: the scopes that limit each role's queries. Every query for a person's data goes through a scope; hidden records answer 404. Hiding a link in React is never authorization.
- `app/core/errors.py`: one error shape, `{"detail", "fields"}`. Raise `Problem`, `invalid(field=...)`, `not_found()`.
- `app/shared/audit.py`: writes change history automatically from session events.
- `app/features/dashboard/insights.py`: "Needs attention" rules. `app/features/exams/results.py`: grades and results.
- `app/scripts/`: demo data and the one-time import from the old Django database.
- `frontend/src/main.tsx`: routes and role guards. `src/lib/api.ts`: `useGet`, `useSend`, `send`; always use these, they add the header the API requires.

## Key Business Rules

- One current academic year (partial unique index).
- Roll numbers are unique per year and section; one enrollment per student per year.
- Attendance is unique per enrollment and date. Percentage is `(present + late) / total`; leave stays in the denominator.
- Marks are unique per paper and enrollment. A missing or absent mark makes a result incomplete; a pass needs every subject passed.
- Grades use the configured scale, otherwise the default in `app/features/exams/results.py`.
- Student fees are unique per enrollment and fee structure. Payments may be partial but never exceed the balance; the fee row is locked while paying.
- Fee status is derived: paid, partial, pending or overdue.
- Teachers publish notices only with `can_publish_notices`, and manage only their own.
- Timetable entries may not overlap for the same section or teacher.
- Reviewed homework can no longer be changed by the student.
- Academic and financial records are deactivated or kept, not deleted.

## UI Conventions

- Reuse `src/components/app/`: `PageHead`, `Section`, `DataTable`, `Loaded`, `Empty`, `RecordForm`, `MarkGlyph`. `src/components/ui/` is shadcn/ui; add with `npx shadcn@latest add <name>`.
- The look is school stationery: ink blue; red only for problems; highlighter yellow only for "you are here" or "waiting for you"; ruled sections rather than cards. Use the tokens in `src/index.css`, not raw colours. Check light and dark.
- Sentence case, plain verbs, and a button's name matches its confirmation.
- Wide tables scroll inside a `relative overflow-x-auto` box (without `relative`, `sr-only` text widens the page on phones).
- Report cards and receipts print cleanly; PDF is the browser's print dialog.

## Testing

Run before finishing: `pytest`, `ruff check`, `alembic check`, `tsc -b`, `npm run build`. Tests use a real PostgreSQL (`TEST_DATABASE_URL`, wiped every run). Add tests for new workflows and for the roles that must be refused.

## Environment and Security

- Settings are in `app/core/config.py`, documented in `backend/.env.example`. Unset `ENVIRONMENT` means production.
- Never commit `.env`, `*.sqlite3`, uploads, venvs or secrets.
- Never store card details.
- The CSP allows scripts from this origin only: no inline scripts or CDNs.

## Known Limitations

- No online payments by design. PDFs come from the browser's print dialog.
- Attendance has no lock period.
- Emails are sent only for password resets.
