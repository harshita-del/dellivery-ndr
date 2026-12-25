from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    APP_NAME: str = "Dellivery NDR Recovery Engine"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    EVAL_ENABLED: bool = False
    
    APP_NAME: str = "Dellivery NDR Recovery Engine"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    EVAL_ENABLED: bool = False

    TMS_BASE_URL: str = "https://d2fx6o52qv8n2b.cloudfront.net"
    TMS_API_KEY: str
    TMS_TIMEOUT_SECONDS: int = 20
    GEMINI_API_KEY: str
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    DATABASE_URL: str = (
        "postgresql+asyncpg://postgres:postgres@localhost:5432/dellivery"
    )

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()