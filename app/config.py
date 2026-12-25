"""Settings loaded from environment variables or .env."""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Local Product Finder"
    app_version: str = "1.0.0"
    database_url: str = "sqlite:///./product_finder.db"
    auto_create_tables: bool = True
    auto_seed: bool = True
    allow_demo_reset: bool = True
    upload_folder: str = "uploads"
    max_upload_bytes: int = 5 * 1024 * 1024  # 5 MB
    default_radius_km: float = 5.0


@lru_cache
def get_settings() -> Settings:
    return Settings()
