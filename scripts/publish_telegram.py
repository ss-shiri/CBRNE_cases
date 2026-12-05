from __future__ import annotations

import html
import json
import os
import sys
import urllib.request
import urllib.error

from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent

LATEST = ROOT / "latest.json"

STATE = ROOT / ".telegram-published.json"

TOKEN = os.getenv(
    "TELEGRAM_BOT_TOKEN",
    ""
).strip()

CHANNEL = os.getenv(
    "TELEGRAM_CHANNEL_ID",
    ""
).strip()

SITE_URL = os.getenv(
    "SITE_URL",
    "https://ss-shiri.github.io/CBRNE_cases"
).rstrip("/")


def read_state():

    if not STATE.exists():
        return {}

    try:
        return json.loads(
            STATE.read_text(encoding="utf-8")
        )

    except Exception:
        return {}


def save_state(data):

    STATE.write_text(
        json.dumps(
            data,
            indent=2,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )


def safe(value):

    return html.escape(
        str(value or ""),
        quote=True
    )


def send_message(text):

    endpoint = (
        f"https://api.telegram.org/"
        f"bot{TOKEN}/sendMessage"
    )

    payload = {
        "chat_id": CHANNEL,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }

    request = urllib.request.Request(
        endpoint,
        data=json.dumps(
            payload,
            ensure_ascii=False
        ).encode("utf-8"),
        headers={
            "Content-Type": "application/json"
        },
        method="POST"
    )

    try:

        with urllib.request.urlopen(
            request,
            timeout=40
        ) as response:

            result = json.loads(
                response.read().decode("utf-8")
            )

        if not result.get("ok"):
            raise RuntimeError(
                str(result)
            )

        return result["result"]["message_id"]

    except urllib.error.HTTPError as exc:

        error = exc.read().decode(
            "utf-8",
            errors="replace"
        )

        raise RuntimeError(
            f"Telegram API error: {error}"
        ) from exc


def build_message(data, language):

    report = data[language]

    native = language == "native"

    case_id = safe(
        data["case_id"]
    )

    title = safe(
        report["title"]
    )

    summary = safe(
        report["executive_summary"]
    )

    analysis = safe(
        report["technical_analysis"]
    )

    country = safe(
        data["country"]
    )

    region = safe(
        data["region"]
    )

    category = safe(
        data["category"]
    )

    severity = safe(
        data["severity"]
    )

    findings = report.get(
        "osint_findings",
        []
    )

    timeline = report.get(
        "timeline",
        []
    )

    sources = data.get(
        "sources",
        []
    )

    page = (
        "index-native.html"
        if native
        else "index.html"
    )

    page_url = (
        f"{SITE_URL}/{page}"
    )

    lines = [
        "<b>CBRNE WEEKLY OSINT DOSSIER</b>",
        "",
        f"<b>{title}</b>",
        "",
        f"<b>Case:</b> {case_id}",
        f"<b>Domain:</b> {category}",
        f"<b>Severity:</b> {severity}",
        f"<b>Location:</b> {country} / {region}",
        "",
        "<b>EXECUTIVE SUMMARY</b>",
        summary[:1200],
        "",
        "<b>TECHNICAL &amp; SAFETY ASSESSMENT</b>",
        analysis[:1000],
        "",
        "<b>KEY FINDINGS</b>"
    ]

    for item in findings[:5]:

        lines.append(
            "• " + safe(item)[:400]
        )

    if timeline:

        lines.extend([
            "",
            "<b>CHRONOLOGY</b>"
        ])

        for item in timeline[:4]:

            lines.append(
                "• <b>"
                + safe(item.get("date"))
                + "</b> — "
                + safe(item.get("event"))[:350]
            )

    if sources:

        lines.extend([
            "",
            "<b>RESEARCH SOURCES</b>"
        ])

        for source in sources[:5]:

            url = safe(
                source["url"]
            )

            name = safe(
                source.get(
                    "title",
                    "Source"
                )
            )

            lines.append(
                f'<a href="{url}">{name}</a>'
            )

    lines.extend([
        "",
        f'<a href="{page_url}">'
        "READ FULL DOSSIER"
        "</a>",
        "",
        "<i>Public safety and OSINT monitoring.</i>"
    ])

    message = "\n".join(lines)

    if len(message) > 4000:

        raise RuntimeError(
            "Telegram message exceeds safe length. "
            "Shorten the report before publishing."
        )

    return message


def main():

    if not TOKEN:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN is missing."
        )

    if not CHANNEL:
        raise RuntimeError(
            "TELEGRAM_CHANNEL_ID is missing."
        )

    if not LATEST.exists():
        raise RuntimeError(
            "latest.json does not exist."
        )

    data = json.loads(
        LATEST.read_text(
            encoding="utf-8"
        )
    )

    case_id = data["case_id"]

    state = read_state()

    published = state.setdefault(
        "published",
        {}
    )

    case_state = published.setdefault(
        case_id,
        {}
    )

    for language in ("en", "native"):

        if case_state.get(language):

            print(
                f"{language} already published."
            )

            continue

        message = build_message(
            data,
            language
        )

        print(
            f"Publishing {case_id}: {language}"
        )

        message_id = send_message(
            message
        )

        case_state[language] = {
            "message_id": message_id
        }

        save_state(state)

        print(
            f"{language} published. "
            f"Message ID: {message_id}"
        )

    print(
        f"Telegram publication completed: {case_id}"
    )


if __name__ == "__main__":

    try:
        main()

    except Exception as exc:

        print(
            f"TELEGRAM ERROR: {exc}",
            file=sys.stderr
        )

        sys.exit(1)
