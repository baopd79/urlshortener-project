from pydantic import AnyHttpUrl, TypeAdapter, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_HTTP_URL_ADAPTER = TypeAdapter(AnyHttpUrl)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql+asyncpg://urluser:urlpass@localhost:5432/urlshortener"
    test_database_url: str | None = None
    redis_url: str = "redis://localhost:6379/0"
    base_url: str = "http://localhost:8000"
    log_level: str = "INFO"

    @field_validator("base_url")
    @classmethod
    def normalize_base_url(cls, value: str) -> str:
        return str(_HTTP_URL_ADAPTER.validate_python(value)).rstrip("/")

    @field_validator("log_level")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        log_level = value.upper()
        allowed_log_levels = {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG", "NOTSET"}
        if log_level not in allowed_log_levels:
            raise ValueError(f"log_level must be one of: {', '.join(sorted(allowed_log_levels))}")
        return log_level


settings = Settings()
