"""Configuration: infrastructure-only env (spec §2.1)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg2://riqtit_savings:riqtit_savings@localhost:5433/riqtit_savings"
    redis_url: str = "redis://localhost:6379/0"
    chat_internal_url: str = "http://localhost:3000"
    chat_oauth_client_id: str = ""
    chat_oauth_client_secret: str = ""
    master_encryption_key: str = ""
    app_base_url: str = "http://localhost:8000"
    env: str = "production"

    @property
    def oauth_redirect_uri(self) -> str:
        return f"{self.app_base_url.rstrip('/')}/auth/callback"


@lru_cache
def get_settings() -> Settings:
    return Settings()
