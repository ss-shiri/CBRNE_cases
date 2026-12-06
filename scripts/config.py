from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent.parent


def env_str(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


def env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class Settings:

    # Application
    app_name: str = "CBRNE Intelligence"
    app_version: str = "2.0.0"

    # Paths
    root_dir: Path = ROOT_DIR
    scripts_dir: Path = ROOT_DIR / "scripts"
    archive_dir: Path = ROOT_DIR / "archive"
    templates_dir: Path = ROOT_DIR / "templates"
    assets_dir: Path = ROOT_DIR / "assets"
    data_dir: Path = ROOT_DIR / "data"
    tests_dir: Path = ROOT_DIR / "tests"

    # Google Gemini API
    gemini_api_key: str = env_str("GEMINI_API_KEY")

    gemini_model: str = env_str(
        "GEMINI_MODEL",
        "gemini-2.5-flash"
    )

    gemini_timeout: int = env_int(
        "GEMINI_TIMEOUT",
        240
    )

    gemini_max_retries: int = env_int(
        "GEMINI_MAX_RETRIES",
        3
    )

    gemini_max_tokens: int = env_int(
        "GEMINI_MAX_TOKENS",
        12000
    )

    gemini_temperature: float = env_float(
        "GEMINI_TEMPERATURE",
        0.2
    )

    # Web Search
    web_search_enabled: bool = (
        env_str("WEB_SEARCH_ENABLED", "true").lower()
        == "true"
    )

    web_search_engine: str = env_str(
        "WEB_SEARCH_ENGINE",
        "auto"
    )

    web_search_max_results: int = env_int(
        "WEB_SEARCH_MAX_RESULTS",
        10
    )

    minimum_sources: int = env_int(
        "MINIMUM_SOURCES",
        2
    )

    maximum_sources: int = env_int(
        "MAXIMUM_SOURCES",
        15
    )

    # Publication
    site_url: str = env_str(
        "SITE_URL",
        "https://ss-shiri.github.io/CBRNE_cases"
    ).rstrip("/")

    # Reporting
    default_native_language: str = env_str(
        "DEFAULT_NATIVE_LANGUAGE",
        "fa"
    )

    reporting_timezone: str = "UTC"

    # Telegram
    telegram_bot_token: str = env_str(
        "TELEGRAM_BOT_TOKEN"
    )

    telegram_channel_id: str = env_str(
        "TELEGRAM_CHANNEL_ID"
    )

    telegram_enabled: bool = (
        env_str("TELEGRAM_ENABLED", "true").lower()
        == "true"
    )

    # Runtime
    environment: str = env_str(
        "ENVIRONMENT",
        "production"
    )

    log_level: str = env_str(
        "LOG_LEVEL",
        "INFO"
    )

    @property
    def latest_file(self) -> Path:
        return self.root_dir / "latest.json"

    @property
    def manifest_file(self) -> Path:
        return self.archive_dir / "manifest.json"

    @property
    def english_index(self) -> Path:
        return self.root_dir / "index.html"

    @property
    def native_index(self) -> Path:
        return self.root_dir / "index-native.html"

    @property
    def archive_index(self) -> Path:
        return self.root_dir / "archive.html"

    def validate(self) -> None:

        if not self.gemini_api_key:
            raise RuntimeError(
                "GEMINI_API_KEY is not configured."
            )

        if not self.gemini_model:
            raise RuntimeError(
                "GEMINI_MODEL cannot be empty."
            )

        if not self.site_url.startswith("https://"):
            raise RuntimeError(
                "SITE_URL must use HTTPS."
            )

        if self.gemini_timeout <= 0:
            raise RuntimeError(
                "GEMINI_TIMEOUT must be positive."
            )

        if self.gemini_max_retries < 1:
            raise RuntimeError(
                "GEMINI_MAX_RETRIES must be at least 1."
            )

        if self.gemini_max_tokens <= 0:
            raise RuntimeError(
                "GEMINI_MAX_TOKENS must be positive."
            )

        if not 0 <= self.gemini_temperature <= 2:
            raise RuntimeError(
                "GEMINI_TEMPERATURE must be between 0 and 2."
            )

        if self.minimum_sources < 1:
            raise RuntimeError(
                "MINIMUM_SOURCES must be at least 1."
            )

        if self.maximum_sources < self.minimum_sources:
            raise RuntimeError(
                "MAXIMUM_SOURCES cannot be smaller "
                "than MINIMUM_SOURCES."
            )


settings = Settings()
