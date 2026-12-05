from future import annotations

import os from pathlib import Path

============================================================
PROJECT ROOT
============================================================

ROOT = Path(file).resolve().parent

DATA_DIR = ROOT / "data"

ARCHIVE_DIR = ROOT / "archive"

CASES_DIR = ARCHIVE_DIR / "cases"

TEMPLATES_DIR = ROOT / "templates"

============================================================
DATA FILES
============================================================

LATEST_FILE = DATA_DIR / "latest.json"

MANIFEST_FILE = ARCHIVE_DIR / "manifest.json"

TELEGRAM_STATE = DATA_DIR / "telegram_state.json"

============================================================
WEBSITE CONFIGURATION
============================================================

SITE_URL = os.getenv( "SITE_URL", "https://ss-shiri.github.io/CBRNE_cases/" ).rstrip("/")

============================================================
OPENROUTER CONFIGURATION
============================================================

OPENROUTER_API_KEY = os.getenv( "OPENROUTER_API_KEY", "" ).strip()

OPENROUTER_MODEL = os.getenv( "OPENROUTER_MODEL", "openrouter/free" ).strip()

OPENROUTER_BASE_URL = ( "https://openrouter.ai/api/v1" )

OPENROUTER_CHAT_URL = ( f"{OPENROUTER_BASE_URL}/chat/completions" )

OPENROUTER_TIMEOUT = int( os.getenv("OPENROUTER_TIMEOUT", "180") )

OPENROUTER_MAX_RETRIES = int( os.getenv("OPENROUTER_MAX_RETRIES", "4") )

============================================================
TELEGRAM CONFIGURATION
============================================================

TELEGRAM_BOT_TOKEN = os.getenv( "TELEGRAM_BOT_TOKEN", "" ).strip()

TELEGRAM_CHANNEL_ID = os.getenv( "TELEGRAM_CHANNEL_ID", "" ).strip()

TELEGRAM_ENABLED = bool( TELEGRAM_BOT_TOKEN and TELEGRAM_CHANNEL_ID )

MAX_TELEGRAM_MESSAGE = 3800

============================================================
GENERAL CONFIGURATION
============================================================

MAX_REPORT_RETRIES = 3

DEFAULT_LANGUAGE = "en"

RTL_LANGUAGES = { "fa", "ar", "he", "ur", "ps", "dv" }

============================================================
DIRECTORY INITIALIZATION
============================================================

for directory in ( DATA_DIR, ARCHIVE_DIR, CASES_DIR, TEMPLATES_DIR, ): directory.mkdir( parents=True, exist_ok=True )

============================================================
CONFIGURATION VALIDATION
============================================================

def validate_openrouter_config():

if not OPENROUTER_API_KEY:
    raise RuntimeError(
        "OPENROUTER_API_KEY is missing. "
        "Configure it in GitHub Actions Secrets."
    )

if not OPENROUTER_MODEL:
    raise RuntimeError(
        "OPENROUTER_MODEL is missing."
    )

if OPENROUTER_TIMEOUT <= 0:
    raise RuntimeError(
        "OPENROUTER_TIMEOUT must be positive."
    )

if OPENROUTER_MAX_RETRIES < 1:
    raise RuntimeError(
        "OPENROUTER_MAX_RETRIES must be at least 1."
    )


def validate_telegram_config():

if TELEGRAM_ENABLED:
    return True

return False
