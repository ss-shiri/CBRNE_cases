import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent

DATA_DIR = ROOT / "data"
ARCHIVE_DIR = ROOT / "archive"
CASES_DIR = ARCHIVE_DIR / "cases"
TEMPLATES_DIR = ROOT / "templates"

LATEST_FILE = DATA_DIR / "latest.json"
MANIFEST_FILE = ARCHIVE_DIR / "manifest.json"
TELEGRAM_STATE = DATA_DIR / "telegram_state.json"

SITE_URL = os.getenv(
    "SITE_URL",
    "https://ss-shiri.github.io/CBRNE_cases"
).rstrip("/")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-2.5-flash"
)

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHANNEL_ID = os.getenv("TELEGRAM_CHANNEL_ID")

TELEGRAM_ENABLED = bool(
    TELEGRAM_BOT_TOKEN and TELEGRAM_CHANNEL_ID
)

MAX_TELEGRAM_MESSAGE = 3800

for directory in [
    DATA_DIR,
    ARCHIVE_DIR,
    CASES_DIR,
    TEMPLATES_DIR,
]:
    directory.mkdir(parents=True, exist_ok=True)
