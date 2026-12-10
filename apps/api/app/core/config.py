"""Environment-based application settings.

Secrets must come from environment variables (server-side only) — never
hardcode them here. See the project-root `.env.example` for variable names.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings, loaded from env vars / a `.env` file."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # Comma-separated browser origins allowed by CORS (local frontend).
    cors_origins: str = "http://localhost:3000"

    # --- Milestone 1 ingestion/analysis limits (defensive ceilings) ---
    # Hard timeout for the shallow `git clone` subprocess, in seconds.
    clone_timeout_seconds: int = 120
    # Maximum number of JS/TS files analysed per repository.
    max_files: int = 2000
    # Maximum size of a single analysed file, in bytes.
    max_file_bytes: int = 1_000_000
    # Maximum combined size of analysed files, in bytes.
    max_total_bytes: int = 50_000_000

    # --- Optional LLM phrasing for answers (v1) ---
    # Evidence-only answers are the normal path. When llm_api_key is set
    # (server-side env only, never exposed), the LLM may rephrase the
    # extractive answer strictly from retrieved evidence.
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    llm_base_url: str = "https://api.openai.com/v1"
    llm_timeout_seconds: int = 20

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse the comma-separated CORS_ORIGINS value into a list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return the singleton Settings instance (cached for the process)."""
    return Settings()
