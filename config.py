from future import annotations

import os from pathlib import Path

ROOT = Path(file).resolve().parent

ARCHIVE_DIR = ROOT / "archive" DATA_DIR = ROOT / "data" CASES_DIR = ARCHIVE_DIR / "cases" TEMPLATES_DIR = ROOT / "templates"

LATEST_FILE = ROOT / "latest.json" MANIFEST_FILE = ARCHIVE_DIR / "manifest.json" TELEGRAM_STATE = ROOT / ".telegram-published.json"

SITE_URL = os.getenv( "SITE_URL", "https://ss-shiri.github.io/CBRNE_cases/" ).rstrip("/")

OPENROUTER_API_KEY = os.getenv( "OPENROUTER_API_KEY", "" ).strip()

OPENROUTER_MODEL = os.getenv( "OPENROUTER_MODEL", "openrouter/free" ).strip()

TELEGRAM_BOT_TOKEN = os.getenv( "TELEGRAM_BOT_TOKEN", "" ).strip()

TELEGRAM_CHANNEL_ID = os.getenv( "TELEGRAM_CHANNEL_ID", "" ).strip()

TELEGRAM_ENABLED = bool( TELEGRAM_BOT_TOKEN and TELEGRAM_CHANNEL_ID )

MAX_TELEGRAM_MESSAGE = 3800

for directory in ( DATA_DIR, ARCHIVE_DIR, CASES_DIR, TEMPLATES_DIR, ): directory.mkdir( parents=True, exist_ok=True )
