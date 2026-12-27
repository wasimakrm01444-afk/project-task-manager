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


@lru_cache
def get_settings() -> Settings:
    return Settings()
