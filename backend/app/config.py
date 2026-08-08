from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    google_places_api_key: str = ""
    serpapi_api_key: str = ""
    openai_api_key: str = ""

    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    max_concurrent_enrichments: int = 3
    request_timeout_seconds: int = 20
    user_agent: str = "BizScout/1.0 (+https://local.bizscout)"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def has_google(self) -> bool:
        return bool(self.google_places_api_key.strip())

    @property
    def has_serpapi(self) -> bool:
        return bool(self.serpapi_api_key.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
