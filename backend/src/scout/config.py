"""Runtime settings. Secrets come from the repo-root .env (never committed)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    # keys (env names are case-insensitive: adzuna_id == ADZUNA_ID)
    ADZUNA_ID: str = ""
    ADZUNA_KEY: str = ""
    GOOGLE_API_KEY: str = ""
    CLOUDFLARE_ACCOUNT_ID: str = ""
    # accepts either name in .env
    CLOUDFLARE_API_TOKEN: str = Field(
        default="", validation_alias=AliasChoices("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_WORKER_API_TOKEN")
    )

    # models (provider-agnostic "provider:model" strings for init_chat_model)
    REASONING_MODEL: str = "google_genai:gemini-3.1-flash-lite"
    FAST_MODEL: str = "google_genai:gemini-3.1-flash-lite"
    FALLBACK_MODEL: str = "google_genai:gemini-3.1-flash-lite"
    CLEF_MODEL: str = "@cf/cloudflare/clef"

    JOBS_MODE: Literal["live", "replay", "record"] = "live"

    # run limits
    MIN_CORE: int = 25
    RUN_CALL_BUDGET: int = 8
    PAGE_CAP: int = 6
    VARIANT_CAP: int = 3
    MAX_BROADEN: int = 2
    MAX_CLARIFY_ROUNDS: int = 2
    BATCH_SIZE: int = 50
    MAX_CONCURRENCY: int = 3
    THETA: float = 0.75
    GRAY_LOW: float = 0.55
    RATE_LIMIT_PER_MIN: int = 5

    @property
    def cache_dir(self) -> Path:
        return REPO_ROOT / "backend" / ".cache"

    @property
    def recordings_dir(self) -> Path:
        return REPO_ROOT / "data" / "recordings"


@lru_cache
def get_settings() -> Settings:
    return Settings()
