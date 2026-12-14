"""Application settings, loaded from environment variables (or a local .env)."""
from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    supabase_url: str
    supabase_anon_key: str
    supabase_jwt_secret: str | None = None

    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "acadai_4b_v8:latest"
    ollama_timeout_seconds: float = Field(default=120, gt=0, le=150)
    ollama_num_ctx: int = Field(default=8192, ge=2048)
    ollama_num_predict: int = Field(default=1024, ge=128)
    ollama_token: str | None = None  # only for an authenticated reverse proxy
    ollama_think: bool = False
    ollama_keep_alive: str = "15m"

    frontend_origins: str = "http://localhost:5173"
    frontend_origin_regex: str | None = None

    ai_rate_limit_per_minute: int = 15

    @field_validator("supabase_url", "ollama_base_url")
    @classmethod
    def _strip_trailing_slash(cls, value: str) -> str:
        return value.strip().rstrip("/")

    @field_validator("supabase_jwt_secret", "ollama_token", "frontend_origin_regex")
    @classmethod
    def _empty_to_none(cls, value: str | None) -> str | None:
        return value or None

    @property
    def origins(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.frontend_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
