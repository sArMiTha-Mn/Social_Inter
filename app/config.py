"""Centralized environment-driven configuration for IntraSocial."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "IntraSocial"
    environment: str = "development"

    api_host: str = "0.0.0.0"
    api_port: int = 8000
    ui_host: str = "0.0.0.0"
    ui_port: int = 8501
    api_base_url: str = "http://127.0.0.1:8000"

    tls_enabled: bool = False
    tls_cert_path: str = "certs/cert.pem"
    tls_key_path: str = "certs/key.pem"

    jwt_secret_key: str = Field(
        default="dev-only-insecure-secret-change-me-in-env-file-32chars",
        min_length=16,
    )
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480

    database_path: str = "data/intrasocial.db"
    cors_origins: str = "*"
    default_feed_batch_size: int = 10

    @property
    def resolved_db_path(self) -> Path:
        path = Path(self.database_path)
        if not path.is_absolute():
            path = BASE_DIR / path
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def resolved_cert_path(self) -> Path:
        path = Path(self.tls_cert_path)
        return path if path.is_absolute() else BASE_DIR / path

    @property
    def resolved_key_path(self) -> Path:
        path = Path(self.tls_key_path)
        return path if path.is_absolute() else BASE_DIR / path

    @property
    def cors_origin_list(self) -> List[str]:
        raw = self.cors_origins.strip()
        if raw == "*":
            return ["*"]
        return [item.strip() for item in raw.split(",") if item.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
