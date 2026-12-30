from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    """Application settings loaded from environment variables (or .env)."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    postgres_db: str = "project_task_manager"
    postgres_user: str = "ptm_user"
    postgres_password: str = ""
    postgres_host: str = "db"
    postgres_port: int = 5432

    database_url: str | None = None
    timezone: str = "Asia/Kolkata"

    secret_key: str = ""
    demo_user_password: str = ""
    admin_password: str = ""
    cookie_secure: bool = False

    # Optional SMTP settings (app works without them; reminders return 503 if unset).
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""

    upload_dir: str = "/data/uploads"

    def get_database_url(self) -> str:
        """Return DATABASE_URL if set; otherwise build it safely from POSTGRES_* values."""
        if self.database_url:
            return self.database_url
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password,
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        ).render_as_string(hide_password=False)

    def require_secret_key(self) -> str:
        """Ensure SECRET_KEY is configured before signing or verifying JWT tokens."""
        key = self.secret_key.strip()
        if not key:
            raise RuntimeError("SECRET_KEY is missing. Set SECRET_KEY in your .env file.")
        return key

    def require_demo_password(self) -> str:
        """Ensure DEMO_USER_PASSWORD is set and at least 8 characters long."""
        password = self.demo_user_password
        if not password or len(password) < 8:
            raise RuntimeError(
                "DEMO_USER_PASSWORD must be set in .env and be at least 8 characters long."
            )
        return password

    def require_admin_password(self) -> str:
        """Ensure ADMIN_PASSWORD is set and at least 8 characters long."""
        password = self.admin_password
        if not password or len(password) < 8:
            raise RuntimeError(
                "ADMIN_PASSWORD must be set in .env and be at least 8 characters long."
            )
        return password

    def is_smtp_configured(self) -> bool:
        return bool(
            self.smtp_host.strip()
            and self.smtp_port > 0
            and self.smtp_user.strip()
            and self.smtp_password.strip()
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
