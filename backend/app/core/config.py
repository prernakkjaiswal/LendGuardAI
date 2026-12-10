"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any
from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    app_name: str = "LendGuard AI"
    app_env: str = "development"
    api_prefix: str = "/api/v1"

    # Extraction / LLM settings
    llm_mode: str = "heuristic"  # heuristic | openai_compatible
    llm_api_key: str = ""
    llm_base_url: str = ""
    llm_model: str = ""
    lora_base_model: str = "Qwen/Qwen2.5-3B-Instruct"
    lora_adapter_path: str = str(ROOT_DIR / "ml" / "outputs" / "lendguard-lora")

    # RAG settings
    vector_store: str = "local"  # chroma | local
    chroma_persist_dir: str = str(ROOT_DIR / "data" / "chroma_db")
    rbi_corpus_dir: str = str(ROOT_DIR / "data" / "rbi_circulars")
    gold_prices_path: str = str(ROOT_DIR / "data" / "gold_prices" / "india_gold_inr.json")

    # Vernacular TTS settings
    voice_provider: str = "fallback"  # sarvam | bhashini | fallback
    sarvam_api_key: str = ""
    bhashini_api_key: str = ""
    bhashini_user_id: str = ""

    # Upload & rate-limit safeguards
    max_upload_mb: int = 10
    rate_limit_per_minute: int = 60

    # CORS (supports comma-separated string or JSON list via CORS_ORIGINS env var)
    cors_origins: Annotated[list[str], NoDecode] = [
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]
    cors_origin_regex: str = r"^chrome-extension://.*$"

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: Any) -> list[str]:
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                import json

                return [str(x).strip() for x in json.loads(stripped) if str(x).strip()]
            return [item.strip() for item in stripped.split(",") if item.strip()]
        return list(value)

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
