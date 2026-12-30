# Deploying

One Docker image holds the API and the built web app. On start it updates the database tables, creates the first administrator if there is none, and serves the site.

## Render

`render.yaml` defines the web service and a PostgreSQL database.

1. Push the repository to GitHub.
2. In Render choose **New > Blueprint** and pick the repository.
3. Enter `ADMIN_PASSWORD` when asked: at least 10 characters.
4. Apply. Sign in as `admin`, then change the password and remove `ADMIN_PASSWORD` from the service.

If the old Django version already runs on Render, its service uses the Python runtime. Delete that service or give the new one another name, **but keep the old database** until the import below is done.

### Moving existing data

Import before the first administrator exists, because the import needs an empty database. Leave `ADMIN_PASSWORD` out for the first deploy, then from your computer:

```powershell
cd backend
$env:DATABASE_URL = "<external address of the new database>"
uv run python -m app.cli import-django "<external address of the old database, or the path to db.sqlite3>"
Remove-Item Env:DATABASE_URL
```

The old and new tables have different names, so both addresses may be the same database. Old accounts and passwords carry on working.

## Anywhere else

```bash
docker build -t student-management .
docker run -p 8000:8000 --env-file production.env student-management
```

Put it behind HTTPS: in production the session cookie is only sent over a secure connection.

## Settings

| Name | Needed | Meaning |
|---|---|---|
| `DATABASE_URL` | yes | PostgreSQL address |
| `ENVIRONMENT` | | `production` unless set to `development` |
| `PUBLIC_URL` | not on Render | Address used in emails |
| `ALLOWED_HOSTS` | not on Render, unless you add your own domain | Host names to answer, separated by commas |
| `CLIENT_IP_HEADER` | behind a proxy | Header holding the visitor's address. Only set it if the proxy always overwrites it |
| `SCHOOL_NAME`, `SCHOOL_TIMEZONE`, `CURRENCY` | | Name, time zone for "today", symbol before amounts |
| `ADMIN_USERNAME`, `ADMIN_PASSWORD` | first start | First administrator |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | for reset emails | Without these, an administrator resets passwords from **Sign-in accounts** |

## Before real use

- Free database plans expire and may have no backups. Use a paid plan, or schedule `pg_dump`.
- Photos and homework files are stored in the database, so a redeploy does not lose them and one backup covers everything.
