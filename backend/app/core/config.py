from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    environment: str = "production"
    database_url: str
    test_database_url: str | None = None

    school_name: str = "Student Management System"
    school_timezone: str = "UTC"
    currency: str = ""

    # Public address of the site, used for links in emails and origin checks.
    public_url: str = "http://127.0.0.1:8000"
    render_external_hostname: str | None = None
    allowed_hosts: str = "127.0.0.1,localhost"
    # Header holding the visitor's address when a proxy that always sets it is in front.
    client_ip_header: str | None = None

    session_hours: int = 12
    login_max_failures: int = 8
    login_window_minutes: int = 15

    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from: str | None = None

    # Early-warning thresholds
    risk_attendance_percent: float = 75
    risk_min_days: int = 5
    risk_exam_percent: float = 40

    static_dir: Path = BACKEND_DIR.parent / "frontend" / "dist"

    @field_validator("database_url", "test_database_url")
    @classmethod
    def use_psycopg(cls, value: str | None) -> str | None:
        if not value:
            return None
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value.removeprefix(prefix)
        if not value.startswith("postgresql+psycopg://"):
            raise ValueError("must be a PostgreSQL connection string")
        return value

    @field_validator("school_timezone")
    @classmethod
    def known_timezone(cls, value: str) -> str:
        ZoneInfo(value)
        return value

    @model_validator(mode="after")
    def render_defaults(self):
        if self.render_external_hostname:
            self.public_url = f"https://{self.render_external_hostname}"
        return self

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    @property
    def hosts(self) -> list[str]:
        hosts = [h.strip() for h in self.allowed_hosts.split(",") if h.strip()]
        if self.render_external_hostname:
            hosts.append(self.render_external_hostname)
        return hosts


@lru_cache
def get_settings() -> Settings:
    return Settings()
