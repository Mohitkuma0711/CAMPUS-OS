from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    app_name: str = Field(default="CareerOS Opportunities API", alias="APP_NAME")
    debug: bool = Field(default=True, alias="APP_DEBUG")

    supabase_url: Optional[str] = Field(default=None, alias="SUPABASE_URL")
    supabase_publishable_key: Optional[str] = Field(default=None, alias="SUPABASE_PUBLISHABLE_KEY")
    supabase_db_url: Optional[str] = Field(default=None, alias="SUPABASE_DB_URL")
    local_db_path: str = Field(
        default=str(PROJECT_ROOT / "env" / "job-scraper.localdb.json"),
        alias="LOCAL_DB_PATH",
    )
    openai_api_key: Optional[str] = Field(default=None, alias="OPENAI_API_KEY")

    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"],
        alias="CORS_ORIGINS",
    )

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / "env" / "job-scraper.env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value):
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
