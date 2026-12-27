"""Backend environment configuration for SpendSaathi."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env", override=False)


def _as_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    """Application settings loaded strictly from backend environment variables."""

    demo_mode: bool
    db_path: Path
    llm_provider: str
    llm_api_key: str | None
    llm_base_url: str
    llm_model: str
    youtube_api_key: str | None
    youtube_api_terms_ack: bool
    firebase_enabled: bool = False
    firebase_project_id: str | None = None
    firebase_api_key: str | None = None
    cors_origins: tuple[str, ...] = (
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "https://spend-saathi.vercel.app",
    )

    @property
    def has_llm_key(self) -> bool:
        return bool(self.llm_api_key and self.llm_api_key.strip())

    @property
    def has_youtube_key(self) -> bool:
        return bool(self.youtube_api_key and self.youtube_api_key.strip())

    @property
    def has_firebase_config(self) -> bool:
        return bool(
            self.firebase_enabled
            and self.firebase_project_id
            and self.firebase_project_id.strip()
            and self.firebase_api_key
            and self.firebase_api_key.strip()
        )


def get_settings() -> Settings:
    """Build current settings from process environment."""
    raw_db = os.getenv("SPENDSAATHI_DB_PATH", "backend/data/spendsaathi.db")
    db_path = Path(raw_db)
    if not db_path.is_absolute():
        db_path = ROOT_DIR / db_path

    llm_key = os.getenv("LLM_API_KEY") or None
    yt_key = os.getenv("YOUTUBE_API_KEY") or None
    fb_pid = os.getenv("FIREBASE_PROJECT_ID") or None
    fb_key = os.getenv("FIREBASE_API_KEY") or None
    raw_cors = os.getenv("CORS_ORIGINS", "")
    extra_origins = [o.strip().rstrip("/") for o in raw_cors.split(",") if o.strip()]
    base_origins = (
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "https://spend-saathi.vercel.app",
    )
    cors_origins = tuple(dict.fromkeys([*base_origins, *extra_origins]))

    return Settings(
        demo_mode=_as_bool(os.getenv("SPENDSAATHI_DEMO_MODE"), default=True),
        db_path=db_path,
        llm_provider=os.getenv("LLM_PROVIDER", "openai_compatible"),
        llm_api_key=llm_key,
        llm_base_url=os.getenv("LLM_BASE_URL", "https://api.openai.com/v1"),
        llm_model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
        youtube_api_key=yt_key,
        youtube_api_terms_ack=_as_bool(os.getenv("YOUTUBE_API_TERMS_ACK"), default=False),
        firebase_enabled=_as_bool(os.getenv("FIREBASE_ENABLED"), default=False),
        firebase_project_id=fb_pid,
        firebase_api_key=fb_key,
        cors_origins=cors_origins,
    )
