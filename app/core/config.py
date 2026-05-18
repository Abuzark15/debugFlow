from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Centralized configuration.

    Loads from environment variables and `.env` by default.
    """

    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parents[2] / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="DebugFlow", alias="APP_NAME")
    debug: bool = Field(default=False, alias="DEBUG")
    environment: str = Field(default="local", alias="ENVIRONMENT")

    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    # Prefer a "latest" alias for MVP so it stays compatible as models evolve.
    gemini_model: str = Field(default="gemini-flash-latest", alias="GEMINI_MODEL")

    # CORS: allow the VS Code extension + local dev by default.
    cors_allow_origins: List[str] = Field(
        default_factory=lambda: [
            "http://localhost",
            "http://localhost:3000",
            "http://127.0.0.1",
            "http://127.0.0.1:3000",
        ],
        alias="CORS_ALLOW_ORIGINS",
    )

    # VS Code webviews often use `vscode-webview://<uuid>` origins.
    cors_allow_origin_regex: str = Field(
        default=r"^vscode-webview://.*$",
        alias="CORS_ALLOW_ORIGIN_REGEX",
    )

    # Basic rate limiting knobs (placeholder for future middleware/Redis integration)
    rate_limit_requests: int = Field(default=60, alias="RATE_LIMIT_REQUESTS")
    rate_limit_window_seconds: int = Field(default=60, alias="RATE_LIMIT_WINDOW_SECONDS")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
