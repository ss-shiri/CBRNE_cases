from __future__ import annotations

import html
import json
import os
import sys
import urllib.error
import urllib.request

from pathlib import Path
from urllib.parse import urlparse


ROOT = Path(__file__).resolve().parent.parent

LATEST = ROOT / "latest.json"
STATE = ROOT / ".telegram-published.json"

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
CHANNEL = os.getenv("TELEGRAM_CHANNEL_ID", "").strip()

SITE_URL = os.getenv(
    "SITE_URL",
    "https://ss-shiri.github.io/CBRNE_cases"
).strip().rstrip("/")

# Telegram allows up to 4096 characters for a message.
# Leave some room below the limit for safety.
MAX_MESSAGE_CHARS = 3900


def log(message: str) -> None:
    print(f"[TELEGRAM] {message}", flush=True)


def read_json(path: Path, default):
    if not path.exists():
        return default

    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def save_state(data: dict) -> None:
    temporary = STATE.with_suffix(STATE.suffix + ".tmp")
    temporary.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )
    temporary.replace(STATE)


def plain_text(value, default: str = "") -> str:
    if value is None:
        return default
    if isinstance(value, (dict, list)):
        return default
    return str(value).strip()


def valid_https_url(value) -> str | None:
    url = plain_text(value)

    if not url:
        return None

    try:
        parsed = urlparse(url)
    except ValueError:
        return None

    if (
        parsed.scheme.lower() != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
    ):
        return None

    return url


def send_message(text: str) -> int:
    if not TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is missing.")

    if not CHANNEL:
        raise RuntimeError("TELEGRAM_CHANNEL_ID is missing.")

    endpoint = f"https://api.telegram.org/bot{TOKEN}/sendMessage"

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
        with urllib.request.urlopen(request, timeout=40) as response:
            result = json.loads(
                response.read().decode("utf-8")
            )

    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode(
            "utf-8",
            errors="replace"
        )
        raise RuntimeError(
            f"Telegram API returned HTTP {exc.code}: "
            f"{error_body[:1500]}"
        ) from exc

    except urllib.error.URLError as exc:
        raise RuntimeError(
            f"Could not connect to Telegram: {exc.reason}"
        ) from exc

    except json.JSONDecodeError as exc:
        raise RuntimeError(
            "Telegram returned an invalid JSON response."
        ) from exc

    if not isinstance(result, dict) or not result.get("ok"):
        description = (
            result.get("description", "Unknown Telegram API error")
            if isinstance(result, dict)
            else "Invalid Telegram API response"
        )
        raise RuntimeError(f"Telegram API error: {description}")

    message = result.get("result")
    if not isinstance(message, dict):
        raise RuntimeError(
            "Telegram response did not contain a message result."
        )

    message_id = message.get("message_id")
    if not isinstance(message_id, int):
        raise RuntimeError(
            "Telegram response did not contain a valid message ID."
        )

    return message_id


def build_message(data: dict, language: str) -> str:
    if language not in ("en", "native"):
        raise ValueError(f"Unsupported language: {language}")

    report = data.get(language)
    if not isinstance(report, dict):
        raise RuntimeError(f"Missing or invalid {language} report.")

    native = language == "native"
    labels = report.get("ui_labels", {}) if native else {}
    if not isinstance(labels, dict):
        labels = {}

    def label(key: str, fallback: str) -> str:
        value = plain_text(labels.get(key))
        return value or fallback

    case_id = plain_text(data.get("case_id"), "Unknown case")
    title = plain_text(report.get("title"), "Untitled report")
    summary = plain_text(report.get("executive_summary"))
    analysis = plain_text(report.get("technical_analysis"))
    country = plain_text(data.get("country"), "Unknown")
    region = plain_text(data.get("region"), "Unknown")
    category = plain_text(data.get("category"), "Unknown")
    severity = plain_text(data.get("severity"), "Unknown")

    page = "index-native.html" if native else "index.html"
    page_url = valid_https_url(f"{SITE_URL}/{page}")
    if not page_url:
        raise RuntimeError(
            "SITE_URL must be a valid HTTPS URL."
        )

    parts: list[str] = []
    visible_chars = 0

    def add_line(
        value: str,
        *,
        tag: str | None = None,
        href: str | None = None,
        max_chars: int | None = None
    ) -> None:
        nonlocal visible_chars

        value = plain_text(value)
        separator_size = 1 if parts else 0
        available = MAX_MESSAGE_CHARS - visible_chars - separator_size

        if available <= 0:
            return

        if max_chars is not None:
            available = min(available, max_chars)

        if len(value) > available:
            if available <= 1:
                value = value[:available]
            else:
                value = value[:available - 1].rstrip() + "…"

        escaped = html.escape(value, quote=True)

        if href:
            escaped_href = html.escape(href, quote=True)
            escaped = f'<a href="{escaped_href}">{escaped}</a>'
        elif tag in ("b", "i"):
            escaped = f"<{tag}>{escaped}</{tag}>"

        parts.append(escaped)
        visible_chars += separator_size + len(value)

    def add_blank_line() -> None:
        nonlocal visible_chars

        if parts and visible_chars < MAX_MESSAGE_CHARS:
            parts.append("")
            visible_chars += 1

    add_line("CBRNE WEEKLY OSINT DOSSIER", tag="b")
    add_blank_line()
    add_line(title, tag="b", max_chars=500)
    add_blank_line()

    add_line(f"{label('current_case', 'Case')}: {case_id}")
    add_line(f"{label('domain', 'Domain')}: {category}")
    add_line(f"{label('severity', 'Severity')}: {severity}")
    add_line(
        f"{label('location', 'Location')}: {country} / {region}",
        max_chars=500
    )

    add_blank_line()
    add_line(
        label("executive_summary", "EXECUTIVE SUMMARY").upper(),
        tag="b"
    )
    if summary:
        add_line(summary, max_chars=1200)
    else:
        add_line("No summary was provided.")

    add_blank_line()
    add_line(
        label(
            "technical_analysis",
            "TECHNICAL & SAFETY ASSESSMENT"
        ).upper(),
        tag="b"
    )
    if analysis:
        add_line(analysis, max_chars=900)
    else:
        add_line("No analysis was provided.")

    findings = report.get("osint_findings", [])
    if not isinstance(findings, list):
        findings = []

    add_blank_line()
    add_line(
        label("osint_findings", "KEY FINDINGS").upper(),
        tag="b"
    )

    for finding in findings[:5]:
        text = plain_text(finding)
        if text:
            add_line(f"• {text}", max_chars=400)

    timeline = report.get("timeline", [])
    if not isinstance(timeline, list):
        timeline = []

    if timeline:
        add_blank_line()
        add_line(label("timeline", "CHRONOLOGY").upper(), tag="b")

        for item in timeline[:4]:
            if not isinstance(item, dict):
                continue

            event_date = plain_text(item.get("date"))
            event = plain_text(item.get("event"))

            if event_date or event:
                add_line(
                    f"• {event_date} — {event}".strip(" —"),
                    max_chars=450
                )

    sources = data.get("sources", [])
    if not isinstance(sources, list):
        sources = []

    valid_sources = []
    seen_urls = set()

    for source in sources:
        if not isinstance(source, dict):
            continue

        url = valid_https_url(source.get("url"))
        if not url or url in seen_urls:
            continue

        seen_urls.add(url)
        valid_sources.append((source, url))

    if valid_sources:
        add_blank_line()
        add_line("RESEARCH SOURCES", tag="b")

        for source, url in valid_sources[:5]:
            source_title = plain_text(
                source.get("title"),
                "Source"
            )
            add_line(source_title, href=url, max_chars=300)

    add_blank_line()
    add_line("READ FULL DOSSIER", href=page_url)
    add_blank_line()
    add_line(
        "Public safety and OSINT monitoring.",
        tag="i",
        max_chars=200
    )

    message = "\n".join(parts)

    if not message.strip():
        raise RuntimeError("Generated Telegram message is empty.")

    if visible_chars > MAX_MESSAGE_CHARS:
        raise RuntimeError(
            "Generated Telegram message exceeds the configured limit."
        )

    return message


def main() -> None:
    if not TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is missing.")

    if not CHANNEL:
        raise RuntimeError("TELEGRAM_CHANNEL_ID is missing.")

    if not valid_https_url(SITE_URL):
        raise RuntimeError(
            "SITE_URL must be a valid HTTPS URL."
        )

    if not LATEST.exists():
        raise RuntimeError("latest.json does not exist.")

    data = read_json(LATEST, None)
    if not isinstance(data, dict):
        raise RuntimeError("latest.json is invalid or is not a JSON object.")

    case_id = plain_text(data.get("case_id"))
    if not case_id:
        raise RuntimeError("latest.json does not contain case_id.")

    state = read_json(STATE, {})
    if not isinstance(state, dict):
        state = {}

    published = state.get("published")
    if not isinstance(published, dict):
        published = {}
        state["published"] = published

    case_state = published.get(case_id)
    if not isinstance(case_state, dict):
        case_state = {}
        published[case_id] = case_state

    for language in ("en", "native"):
        if case_state.get(language):
            log(f"{language} already published for {case_id}.")
            continue

        message = build_message(data, language)
        log(f"Publishing {case_id}: {language}")

        message_id = send_message(message)

        case_state[language] = {
            "message_id": message_id
        }
        save_state(state)

        log(
            f"{language} published successfully. "
            f"Message ID: {message_id}"
        )

    log(f"Telegram publication completed: {case_id}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(
            f"TELEGRAM ERROR: {exc}",
            file=sys.stderr,
            flush=True
        )
        sys.exit(1)
