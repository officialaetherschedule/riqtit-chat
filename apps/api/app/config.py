"""Riqtit backend — application configuration."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RIQTIT_", env_file=".env", extra="ignore")

    # Environment: "development" or "production"
    env: str = "development"

    # PostgreSQL connection string
    database_url: str = "postgresql+asyncpg://riqtit:riqtit@localhost:5432/riqtit"

    # Create tables + seed defaults on startup (disable in production; use Alembic)
    auto_create_tables: bool = True
    seed_defaults: bool = True

    # Initial administrator (seeded on first boot when provided)
    admin_username: str = "admin"
    admin_email: str = "admin@example.com"
    admin_password: str = ""

    # Uploads
    upload_dir: str = "./data/uploads"
    max_upload_size_mb: int = 100

    # CORS
    cors_origins: str = "*"

    # Site
    site_url: str = "http://localhost:3000"

    # Session tokens: days until expiry (0 = never expire, mirrors upstream default)
    token_expire_days: int = 0

    # Cross-instance event bridge (Postgres LISTEN/NOTIFY). Single-instance
    # deployments leave this off; the in-process bus is always active.
    notify_bridge: bool = False

    @property
    def cors_origin_list(self) -> list[str]:
        if self.cors_origins.strip() == "*":
            return ["*"]
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
