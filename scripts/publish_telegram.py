import os
import requests

from telegram_formatter import format_telegram_report


def publish_messages(messages):

    token = os.environ.get(
        "TELEGRAM_BOT_TOKEN"
    )

    channel = os.environ.get(
        "TELEGRAM_CHANNEL_ID"
    )

    if not token or not channel:
        raise RuntimeError(
            "Telegram configuration is missing."
        )

    api = (
        f"https://api.telegram.org/"
        f"bot{token}/sendMessage"
    )

    sent = []

    for message in messages:

        response = requests.post(
            api,
            json={
                "chat_id": channel,
                "text": message,
                "parse_mode": "HTML",
                "disable_web_page_preview": False,
            },
            timeout=30,
        )

        response.raise_for_status()

        result = response.json()

        if not result.get("ok"):
            raise RuntimeError(
                f"Telegram API error: {result}"
            )

        sent.append(
            result["result"]["message_id"]
        )

    return sent


def publish_dossier(data):

    site_url = os.getenv(
        "SITE_URL",
        ""
    )

    english = format_telegram_report(
        data,
        language="en",
        site_url=site_url,
    )

    native = format_telegram_report(
        data,
        language="native",
        site_url=site_url,
    )

    english_ids = publish_messages(
        english
    )

    native_ids = publish_messages(
        native
    )

    return {
        "english_message_ids": english_ids,
        "native_message_ids": native_ids,
    }


if __name__ == "__main__":

    import json
    from pathlib import Path

    data = json.loads(
        Path("data/latest.json").read_text(
            encoding="utf-8"
        )
    )

    result = publish_dossier(data)

    print(
        json.dumps(
            result,
            indent=2
        )
    )
