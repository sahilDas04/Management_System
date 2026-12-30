import logging

from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import text
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.staticfiles import StaticFiles

from . import models  # noqa: F401  (every table must be known before the first query)
from .core import errors
from .core.config import get_settings
from .core.db import DB
from .features.academics.router import router as academics
from .features.attendance.router import router as attendance
from .features.auth.router import router as auth
from .features.calendar.router import router as calendar
from .features.conduct.router import router as conduct
from .features.dashboard.router import router as dashboard
from .features.exams.router import router as exams
from .features.fees.router import router as fees
from .features.homework.router import router as homework
from .features.library.router import router as library
from .features.notices.router import router as notices
from .features.people.router import router as people
from .features.timetable.router import router as timetable
from .shared import audit  # noqa: F401  (registers the change-history listener)

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger("sms")
settings = get_settings()

MAX_BODY = 7 * 1024 * 1024
CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; object-src 'none'; "
    "base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)

app = FastAPI(
    title=f"{settings.school_name} API",
    version="2.0.0",
    docs_url=None if settings.is_production else "/api/docs",
    redoc_url=None,
    openapi_url=None if settings.is_production else "/api/openapi.json",
)
errors.install(app)


@app.middleware("http")
async def guard(request: Request, call_next):
    """Refuse forged and oversized requests, and set security headers on every response."""
    refusal = None
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        # Browsers will not let another site add this header without permission we never give.
        same_site = request.headers.get("sec-fetch-site", "same-origin") in ("same-origin", "none")
        if request.headers.get("x-requested-with") != "sms" or not same_site:
            refusal = JSONResponse({"detail": "Request refused.", "fields": {}}, 403)
        length = request.headers.get("content-length", "0")
        if "transfer-encoding" in request.headers or not length.isdigit():
            refusal = JSONResponse({"detail": "Content length required.", "fields": {}}, 411)
        elif int(length) > MAX_BODY:
            refusal = JSONResponse({"detail": "That file is too large.", "fields": {}}, 413)
    if refusal:
        response = refusal
    else:
        try:
            response = await call_next(request)
        except Exception:
            log.exception("Unhandled error on %s %s", request.method, request.url.path)
            response = JSONResponse(
                {"detail": "Something went wrong on our side. Try again.", "fields": {}}, 500
            )
    headers = response.headers
    if request.url.path != "/api/docs":
        headers.setdefault("Content-Security-Policy", CSP)
    headers["X-Content-Type-Options"] = "nosniff"
    headers["X-Frame-Options"] = "DENY"
    headers["Referrer-Policy"] = "same-origin"
    headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    headers["Cross-Origin-Opener-Policy"] = "same-origin"
    if settings.is_production:
        headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    if request.url.path.startswith("/api"):
        headers.setdefault("Cache-Control", "no-store")
    elif request.url.path.startswith("/assets/") and response.status_code == 200:
        # Vite puts a content hash in these names, so a changed file is a new address.
        headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return response


app.add_middleware(GZipMiddleware, minimum_size=1024)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.hosts)

api = APIRouter(prefix="/api")
for router in (
    auth, dashboard, academics, attendance, exams, fees, homework, conduct, library, notices,
    timetable, calendar, people,
):  # fmt: skip
    api.include_router(router)


@api.get("/health", tags=["health"])
def health(db: DB):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


@api.get("/{path:path}", include_in_schema=False)
def unknown_api(path: str):
    return JSONResponse({"detail": "Not found.", "fields": {}}, 404)


app.include_router(api)

# The built React app. In development Vite serves it instead.
if (settings.static_dir / "index.html").is_file():
    app.mount("/assets", StaticFiles(directory=settings.static_dir / "assets"), name="assets")

    @app.get("/favicon.svg", include_in_schema=False)
    def favicon():
        return FileResponse(settings.static_dir / "favicon.svg")

    @app.get("/{path:path}", include_in_schema=False)
    def single_page_app(path: str):
        return FileResponse(
            settings.static_dir / "index.html", headers={"Cache-Control": "no-cache"}
        )
