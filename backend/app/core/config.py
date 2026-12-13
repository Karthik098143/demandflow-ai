from __future__ import annotations

from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    APP_NAME: str = "DemandFlow AI"
    ENVIRONMENT: str = "development"
    DATABASE_URL: str = "sqlite:///./demandflow.db"

    JWT_SECRET_KEY: str = "demandflow-dev-secret-key-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    GEMINI_TIMEOUT_SECONDS: int = 20

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    CHAT_RATE_LIMIT_PER_MINUTE: int = 30
    MAX_CHAT_MESSAGE_LENGTH: int = 2000
    MAX_HISTORY_MESSAGES: int = 12

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
