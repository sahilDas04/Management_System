# Student Management System

A school's registers, marks, fees, timetable and notices in one place, with separate views for the office, teachers, students and parents.

Built with FastAPI, React and PostgreSQL.

## What it does

| Area | Included |
|---|---|
| **Today** | A front page per role: registers still to take, homework to review, fees due, today's lessons |
| **People** | Students, teachers and parents, photos, search from anywhere (Ctrl K), CSV import with a trial run first |
| **Attendance** | Daily register, monthly grid, per-student history, CSV export |
| **Leave** | Families ask, the class teacher answers, approved days fill in the register |
| **Needs attention** | Students with low attendance, failing marks, missing homework or overdue fees |
| **Homework** | Set work, hand in text or a file, review with marks and feedback |
| **Exams** | Papers, mark entry, grades, class results, printable report cards |
| **Fees** | Amounts per class, billing, part payments, printable receipts, overdue list, CSV export |
| **Library** | Books, copies and loans |
| **School** | Timetable with clash checks, calendar and holidays, notices aimed at a role or class |
| **Conduct** | Praise and concerns, optionally shared with the family |
| **Office** | Moving a class up a year, account management, a history of every change |

It records money received; it does not take card payments.

### Who sees what

| Role | Access |
|---|---|
| Administrator | Everything |
| Teacher | Their own classes and subjects |
| Student | Their own record |
| Parent | Their linked children's records |

These rules are enforced by the API, not only by hiding links.

## Run it locally (Windows)

You need [Python 3.12+](https://www.python.org/), [uv](https://docs.astral.sh/uv/), [Node.js 22+](https://nodejs.org/) and [PostgreSQL](https://www.postgresql.org/download/windows/).

```powershell
# 1. Start a private database on port 5433. The first run also writes backend\.env
.\backend\scripts\dev-db.ps1

# 2. API
cd backend
uv sync
uv run alembic upgrade head
uv run python -m app.cli create-admin
uv run uvicorn app.main:app --reload

# 3. In a second terminal, the web app
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. API docs are at <http://localhost:8000/api/docs> in development.

On macOS or Linux, create two PostgreSQL databases yourself, copy `backend/.env.example` to `backend/.env`, fill it in and continue from step 2.

To run it as one process, as production does, run `npm run build` in `frontend` and then start only the API. It serves the built app at <http://localhost:8000>.

### Sample data

```powershell
cd backend
uv run python -m app.cli seed-demo
```

This is refused in production. Sample accounts: `admin` / `admin12345`, `teacher1` / `teacher12345`, `student1` / `student12345`, `parent1` / `parent12345`.

### Bringing data from the old Django version

Into an empty, migrated database:

```powershell
cd backend
uv run python -m app.cli import-django ..\db.sqlite3 --media ..\media
```

The source can also be a `postgres://` address, and `--media` is optional. It copies everything or nothing and only reads the source. Old passwords keep working.

## Checks

```powershell
cd backend
uv run pytest -n 4
uv run ruff check .
uv run alembic check

cd ..\frontend
npx tsc -b
npm run lint
npm run build
```

## Layout

```text
backend/
  app/            API: features/ (one folder per feature), core/, shared/, scripts/, CLI
  migrations/     Alembic
  tests/          pytest against a real PostgreSQL
  scripts/        dev database
frontend/
  src/pages/      one file per area
  src/components/ app/ is ours, ui/ is shadcn/ui
  src/lib/        API client, types, formatting, theme
Dockerfile        builds both into one image
```

See [DEPLOYMENT.md](DEPLOYMENT.md) to put it online.

## Security

- Sessions live in the database behind an HttpOnly, SameSite cookie. Changing a password ends the others.
- Passwords are hashed with Argon2. Repeated failed sign-ins are slowed per account and per address.
- Requests that change anything need a header other sites cannot send, on top of a strict content security policy.
- Records a person may not see answer "not found".
- Uploaded photos are re-encoded; other files are type-checked and only ever downloaded.
- Accounts made by the office start with a temporary password that must be changed.
- Changes are written to a history that administrators can read.

## License

No license has been selected yet.
