"""
Telegram publishing module.

Publishes public research summaries to Telegram.
"""

import os
import requests


TELEGRAM_API = "https://api.telegram.org"


def send_telegram_message(message):
    """Send a text message to a Telegram channel."""

    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")

    if not token:
        raise ValueError("TELEGRAM_BOT_TOKEN is not configured")

    if not chat_id:
        raise ValueError("TELEGRAM_CHAT_ID is not configured")

    url = f"{TELEGRAM_API}/bot{token}/sendMessage"

    payload = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": False,
    }

    response = requests.post(
        url,
        json=payload,
        timeout=30
    )

    response.raise_for_status()

    result = response.json()

    if not result.get("ok"):
        raise RuntimeError("Telegram publishing failed")

    return result


def publish_dossier_summary(dossier):
    """Publish a short research dossier summary."""

    title = dossier.get("title", "CBRNE Research Update")
    summary = dossier.get("summary", "No summary available.")

    message = (
        f"<b>{title}</b>\n\n"
        f"{summary}\n\n"
        "<i>Source-based research and public safety analysis.</i>"
    )

    return send_telegram_message(message)
