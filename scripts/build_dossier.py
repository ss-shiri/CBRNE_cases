from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from google import genai
from google.genai import types
from jinja2 import Environment, FileSystemLoader


# ============================================================
# CONFIGURATION
# ============================================================

ROOT_DIR = Path(__file__).resolve().parent.parent

ARCHIVE_DIR = ROOT_DIR / "archive"
TEMPLATES_DIR = ROOT_DIR / "templates"

MANIFEST_PATH = ARCHIVE_DIR / "manifest.json"
LATEST_JSON = ROOT_DIR / "latest.json"

INDEX_EN = ROOT_DIR / "index.html"
INDEX_NATIVE = ROOT_DIR / "index-native.html"
ARCHIVE_INDEX = ROOT_DIR / "archive.html"

GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
).strip()

SITE_URL = os.getenv(
    "SITE_URL",
    "https://ss-shiri.github.io/CBRNE_cases"
).rstrip("/")

TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHANNEL = os.getenv("TELEGRAM_CHANNEL_ID", "").strip()

PUBLISH_TELEGRAM = (
    os.getenv("PUBLISH_TELEGRAM", "false").lower() == "true"
)

RTL_LANG_CODES = {
    "ar", "he", "fa", "ur", "ps", "yi", "dv"
}

ALLOWED_CATEGORIES = {
    "Chemical",
    "Biological",
    "Radiological",
    "Nuclear",
    "Explosive",
}

ALLOWED_SEVERITIES = {
    "Low",
    "Moderate",
    "High",
    "Critical",
}

ALLOWED_CONFIDENCE = {
    "Low",
    "Moderate",
    "High",
}


# ============================================================
# USER INTERFACE
# ============================================================

EN_UI = {
    "current_case": "Current Dossier",
    "archive": "Archive",
    "severity": "Threat Level",
    "location": "Location",
    "source_lang": "Primary Reporting Language",
    "domain": "CBRNE Domain",
    "primary_location": "Primary Jurisdiction",
    "confidence": "OSINT Confidence",
    "executive_summary": "Executive Summary",
    "technical_analysis": "Technical & Safety Assessment",
    "osint_findings": "Key OSINT Findings",
    "timeline": "Chronology",
    "sources_and_docs": "Verified Sources & Documents",
    "archive_badge": "Dossier Repository",
    "archive_title": "Archived Weekly Cases",
    "cases_count_label": "Archived Cases",
    "no_archive": "No prior weekly dossiers archived yet.",
    "disclaimer": (
        "For analytical and safety awareness only. "
        "No hazardous synthesis or operational instructions."
    ),
}

NATIVE_UI_FALLBACK = {
    "current_case": "Current Dossier",
    "archive": "Archive",
    "severity": "Severity",
    "location": "Location",
    "source_lang": "Language",
    "domain": "Domain",
    "primary_location": "Jurisdiction",
    "confidence": "Confidence",
    "executive_summary": "Executive Summary",
    "technical_analysis": "Technical Assessment",
    "osint_findings": "OSINT Findings",
    "timeline": "Timeline",
    "sources_and_docs": "Sources & Documents",
    "archive_badge": "Archive",
    "archive_title": "Archived Cases",
    "cases_count_label": "Cases",
    "no_archive": "No archived cases yet.",
    "disclaimer": "Open-source analytical dossier.",
}


# ============================================================
# DATE
# ============================================================

def get_week_stamp(
    now: dt.datetime,
) -> tuple[str, str]:

    iso_year, iso_week, _ = now.isocalendar()

    case_id = f"CASE-{iso_year}-W{iso_week:02d}"

    monday = (
        now - dt.timedelta(days=now.weekday())
    ).replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    )

    sunday = monday + dt.timedelta(days=6)

    date_range = (
        f"{monday.strftime('%Y-%m-%d')} "
        f"to {sunday.strftime('%Y-%m-%d')}"
    )

    return case_id, date_range


# ============================================================
# MANIFEST
# ============================================================

def load_manifest() -> list[dict[str, Any]]:

    if not MANIFEST_PATH.exists():
        return []

    try:
        data = json.loads(
            MANIFEST_PATH.read_text(encoding="utf-8")
        )

        return data if isinstance(data, list) else []

    except (json.JSONDecodeError, OSError):
        print("WARNING: Could not read archive manifest.")
        return []


def save_manifest(
    entries: list[dict[str, Any]]
) -> None:

    ARCHIVE_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    MANIFEST_PATH.write_text(
        json.dumps(
            entries,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


# ============================================================
# ARCHIVE PREVIOUS DOSSIER
# ============================================================

def archive_previous_issue(
    manifest: list[dict[str, Any]],
    current_case_id: str,
) -> list[dict[str, Any]]:

    if not INDEX_EN.exists():
        return manifest

    html_text = INDEX_EN.read_text(
        encoding="utf-8"
    )

    match = re.search(
        r"<title>\s*(CASE-\d{4}-W\d{2})\s+—\s+(.*?)</title>",
        html_text,
        re.IGNORECASE | re.DOTALL,
    )

    if not match:
        print("No previous generated dossier to archive.")
        return manifest

    previous_case_id = match.group(1).strip()
    previous_title = html.unescape(
        match.group(2).strip()
    )

    if previous_case_id == current_case_id:
        return manifest

    if any(
        item.get("case_id") == previous_case_id
        for item in manifest
    ):
        return manifest

    ARCHIVE_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    en_filename = (
        f"{previous_case_id.lower()}-en.html"
    )

    shutil.copy2(
        INDEX_EN,
        ARCHIVE_DIR / en_filename,
    )

    native_filename = None
    native_code = "native"

    if INDEX_NATIVE.exists():

        native_html = INDEX_NATIVE.read_text(
            encoding="utf-8"
        )

        lang_match = re.search(
            r'<html[^>]*\blang=["\']([^"\']+)',
            native_html,
            re.IGNORECASE,
        )

        if lang_match:
            native_code = (
                lang_match.group(1).strip().lower()
            )

        native_filename = (
            f"{previous_case_id.lower()}-{native_code}.html"
        )

        shutil.copy2(
            INDEX_NATIVE,
            ARCHIVE_DIR / native_filename,
        )

    manifest.insert(
        0,
        {
            "case_id": previous_case_id,
            "date_range": previous_case_id,
            "category": "CBRNE",
            "country": "International",
            "title_en": previous_title,
            "en_file": en_filename,
            "native_file": native_filename,
            "native_label": native_code.upper(),
        },
    )

    print(f"Archived previous dossier: {previous_case_id}")

    return manifest


# ============================================================
# JSON PARSER
# ============================================================

def parse_json_safely(
    raw_text: str,
) -> dict[str, Any]:

    if not raw_text:
        raise RuntimeError(
            "Gemini returned an empty response."
        )

    cleaned = raw_text.strip()

    cleaned = re.sub(
        r"^```(?:json)?\s*",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )

    cleaned = re.sub(
        r"\s*```$",
        "",
        cleaned,
    )

    try:
        result = json.loads(cleaned)

    except json.JSONDecodeError:

        start = cleaned.find("{")
        end = cleaned.rfind("}")

        if start < 0 or end < 0:
            raise RuntimeError(
                "Gemini did not return valid JSON."
            )

        result = json.loads(
            cleaned[start:end + 1]
        )

    if not isinstance(result, dict):
        raise RuntimeError(
            "Gemini response must be a JSON object."
        )

    return result


# ============================================================
# VALIDATION
# ============================================================

def validate_payload(
    data: dict[str, Any],
) -> dict[str, Any]:

    required = [
        "category",
        "severity",
        "confidence",
        "country",
        "region",
        "native_lang_code",
        "native_lang_label",
        "en",
        "native",
        "sources",
    ]

    for key in required:
        if key not in data:
            raise RuntimeError(
                f"Gemini response is missing field: {key}"
            )

    if data["category"] not in ALLOWED_CATEGORIES:
        raise RuntimeError("Invalid CBRNE category.")

    if data["severity"] not in ALLOWED_SEVERITIES:
        raise RuntimeError("Invalid severity.")

    if data["confidence"] not in ALLOWED_CONFIDENCE:
        raise RuntimeError("Invalid confidence.")

    for language in ("en", "native"):

        section = data[language]

        if not isinstance(section, dict):
            raise RuntimeError(
                f"Invalid {language} section."
            )

        for field in (
            "title",
            "executive_summary",
            "technical_analysis",
            "osint_findings",
            "timeline",
        ):

            if field not in section:
                raise RuntimeError(
                    f"Missing {language}.{field}"
                )

        if not isinstance(
            section["osint_findings"], list
        ):
            raise RuntimeError(
                f"{language}.osint_findings must be a list."
            )

        if not isinstance(
            section["timeline"], list
        ):
            raise RuntimeError(
                f"{language}.timeline must be a list."
            )

    if not isinstance(data["sources"], list):
        raise RuntimeError("Sources must be a list.")

    valid_sources = []

    for source in data["sources"]:

        if not isinstance(source, dict):
            continue

        url = str(source.get("url", "")).strip()

        parsed = urlparse(url)

        if (
            parsed.scheme not in ("https", "http")
            or not parsed.netloc
        ):
            continue

        valid_sources.append({
            "title": str(
                source.get("title", "Source")
            ),
            "url": url,
            "publisher": str(
                source.get("publisher", "")
            ),
            "language_label": str(
                source.get("language_label", "EN")
            ),
        })

    if not valid_sources:
        raise RuntimeError(
            "No valid source URLs were returned."
        )

    data["sources"] = valid_sources

    native = data["native"]

    native.setdefault(
        "ui_labels",
        {},
    )

    return data


# ============================================================
# GEMINI GENERATION
# ============================================================

def generate_cbrne_payload(
    case_id: str,
    date_range: str,
) -> dict[str, Any]:

    api_key = os.getenv(
        "GEMINI_API_KEY",
        "",
    ).strip()

    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is missing. "
            "Add it to GitHub Actions Secrets."
        )

    if not GEMINI_MODEL:
        raise RuntimeError(
            "GEMINI_MODEL is empty."
        )

    print("=" * 60)
    print("CBRNE DOSSIER GENERATION")
    print(f"Case: {case_id}")
    print(f"Model: {GEMINI_MODEL}")
    print("=" * 60)

    client = genai.Client(
        api_key=api_key
    )

    prompt = f"""
You are an independent OSINT research analyst.

MISSION:
Prepare a factual weekly CBRNE public-safety intelligence dossier.

REPORTING PERIOD:
{date_range}

CASE ID:
{case_id}

RESEARCH:
Use Google Search to identify significant developments during
the reporting period.

Prioritize:
- IAEA
- OPCW
- WHO
- CDC
- National public-health agencies
- Environmental regulators
- Nuclear safety regulators
- Official government statements
- Credible international news organizations

SELECT ONE significant, well-documented development.

IMPORTANT SAFETY RESTRICTIONS:
This is a public safety and monitoring publication.

Do not provide:
- Instructions for synthesizing hazardous substances.
- Weapon construction instructions.
- Explosive recipes or designs.
- Pathogen engineering instructions.
- Operational attack guidance.
- Evasion or sabotage instructions.
- Tactical targeting information.

Focus on:
- Public safety.
- Incident reporting.
- Regulatory response.
- Environmental monitoring.
- Public-health implications.
- Emergency preparedness.
- Governance.
- Verified public information.

SOURCE REQUIREMENTS:
Include only sources that you actually found during Google Search.
Never invent URLs.
Prefer official primary sources.
Use full HTTPS URLs whenever possible.

LANGUAGES:
Produce two complete versions.

1. English:
Clear, professional, objective English.

2. Native:
Use the primary reporting language of the jurisdiction
where the reported development occurred.

Identify:
- Country
- Region
- ISO 639-1 language code
- Native language label

OUTPUT:
Return one valid JSON object only.

Required structure:

{{
  "category": "Chemical",
  "severity": "Moderate",
  "confidence": "High",
  "country": "Country",
  "region": "Region",
  "native_lang_code": "en",
  "native_lang_label": "EN",
  "en": {{
    "title": "Report title",
    "executive_summary": "Summary",
    "technical_analysis": "Safety-focused analysis",
    "osint_findings": [
      "Finding 1",
      "Finding 2"
    ],
    "timeline": [
      {{
        "date": "YYYY-MM-DD",
        "event": "Event description"
      }}
    ]
  }},
  "native": {{
    "title": "Localized title",
    "executive_summary": "Localized summary",
    "technical_analysis": "Localized analysis",
    "osint_findings": [
      "Localized finding"
    ],
    "timeline": [
      {{
        "date": "YYYY-MM-DD",
        "event": "Localized event"
      }}
    ],
    "ui_labels": {{
      "current_case": "Localized label",
      "archive": "Localized label",
      "severity": "Localized label",
      "location": "Localized label",
      "source_lang": "Localized label",
      "domain": "Localized label",
      "primary_location": "Localized label",
      "confidence": "Localized label",
      "executive_summary": "Localized label",
      "technical_analysis": "Localized label",
      "osint_findings": "Localized label",
      "timeline": "Localized label",
      "sources_and_docs": "Localized label"
    }}
  }},
  "sources": [
    {{
      "title": "Source title",
      "url": "https://example.org/article",
      "publisher": "Publisher",
      "language_label": "EN"
    }}
  ]
}}

CATEGORY must be one of:
Chemical, Biological, Radiological, Nuclear, Explosive.

SEVERITY must be one of:
Low, Moderate, High, Critical.

CONFIDENCE must be one of:
Low, Moderate, High.

Do not invent an incident.
If evidence is insufficient, select a clearly documented
public safety or regulatory development.

Return JSON only.
"""

    try:

        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                tools=[
                    types.Tool(
                        google_search=types.GoogleSearch()
                    )
                ],
                response_mime_type="application/json",
            ),
        )

    except Exception as exc:

        raise RuntimeError(
            f"Gemini API request failed. "
            f"Model={GEMINI_MODEL}. "
            f"Details: {exc}"
        ) from exc

    if not response.text:
        raise RuntimeError(
            "Gemini returned no text."
        )

    data = parse_json_safely(
        response.text
    )

    data = validate_payload(data)

    data["case_id"] = case_id
    data["date_range"] = date_range

    print("Gemini report generated successfully.")

    return data


# ============================================================
# WEBSITE RENDERING
# ============================================================

def render_pages(
    payload: dict[str, Any],
    manifest: list[dict[str, Any]],
) -> None:

    if not TEMPLATES_DIR.exists():
        raise RuntimeError(
            "templates directory does not exist."
        )

    template_path = (
        TEMPLATES_DIR / "dossier.html"
    )

    if not template_path.exists():
        raise RuntimeError(
            "Missing templates/dossier.html"
        )

    env = Environment(
        loader=FileSystemLoader(
            str(TEMPLATES_DIR)
        ),
        autoescape=True,
    )

    template = env.get_template(
        "dossier.html"
    )

    native_code = (
        payload.get("native_lang_code") or "en"
    ).lower().strip()

    native_label = (
        payload.get("native_lang_label")
        or native_code.upper()
    ).strip()

    native_dir = (
        "rtl"
        if native_code in RTL_LANG_CODES
        else "ltr"
    )

    common_ctx = {
        "case_id": payload["case_id"],
        "date_range": payload["date_range"],
        "category": payload["category"],
        "severity": payload["severity"],
        "confidence": payload["confidence"],
        "country": payload["country"],
        "region": payload["region"],
        "sources": payload["sources"],
        "root_prefix": "",
        "show_lang_switch": True,
        "en_href": "index.html",
        "native_href": "index-native.html",
        "native_label": native_label,
        "is_archive_index": False,
    }

    # ENGLISH

    en = payload["en"]

    en_html = template.render(
        **common_ctx,
        lang_code="en",
        text_dir="ltr",
        active_variant="en",
        title=en["title"],
        executive_summary=en["executive_summary"],
        technical_analysis=en["technical_analysis"],
        osint_findings=en["osint_findings"],
        timeline=en["timeline"],
        ui=EN_UI,
    )

    INDEX_EN.write_text(
        en_html,
        encoding="utf-8",
    )

    # NATIVE LANGUAGE

    native = payload["native"]

    native_ui = {
        **NATIVE_UI_FALLBACK,
        **native.get("ui_labels", {}),
    }

    native_html = template.render(
        **common_ctx,
        lang_code=native_code,
        text_dir=native_dir,
        active_variant="native",
        title=native["title"],
        executive_summary=native["executive_summary"],
        technical_analysis=native["technical_analysis"],
        osint_findings=native["osint_findings"],
        timeline=native["timeline"],
        ui=native_ui,
    )

    INDEX_NATIVE.write_text(
        native_html,
        encoding="utf-8",
    )

    # ARCHIVE INDEX

    updated_manifest = [
        item
        for item in manifest
        if item.get("case_id") != payload["case_id"]
    ]

    archive_html = template.render(
        is_archive_index=True,
        lang_code="en",
        text_dir="ltr",
        root_prefix="",
        show_lang_switch=False,
        entries=updated_manifest,
        ui=EN_UI,
    )

    ARCHIVE_INDEX.write_text(
        archive_html,
        encoding="utf-8",
    )

    # MACHINE-READABLE LATEST REPORT

    LATEST_JSON.write_text(
        json.dumps(
            payload,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    print("Website pages generated successfully.")


# ============================================================
# TELEGRAM PUBLISHER
# ============================================================

def telegram_request(
    method: str,
    data: dict[str, Any],
) -> dict[str, Any]:

    endpoint = (
        f"https://api.telegram.org/"
        f"bot{TELEGRAM_TOKEN}/{method}"
    )

    body = json.dumps(
        data,
        ensure_ascii=False,
    ).encode("utf-8")

    request = urllib.request.Request(
        endpoint,
        data=body,
        headers={
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:

        with urllib.request.urlopen(
            request,
            timeout=30,
        ) as response:

            result = json.loads(
                response.read().decode("utf-8")
            )

    except urllib.error.HTTPError as exc:

        error_body = exc.read().decode(
            "utf-8",
            errors="replace",
        )

        raise RuntimeError(
            f"Telegram API error: {error_body}"
        ) from exc

    except Exception as exc:

        raise RuntimeError(
            f"Telegram connection failed: {exc}"
        ) from exc

    if not result.get("ok"):
        raise RuntimeError(
            f"Telegram rejected message: {result}"
        )

    return result


def split_telegram_text(
    text: str,
    limit: int = 3800,
) -> list[str]:

    chunks = []

    while len(text) > limit:

        position = text.rfind(
            "\n",
            0,
            limit,
        )

        if position < limit // 2:
            position = limit

        chunks.append(
            text[:position]
        )

        text = text[position:].lstrip()

    if text:
        chunks.append(text)

    return chunks


def publish_telegram(
    payload: dict[str, Any],
) -> None:

    if not PUBLISH_TELEGRAM:
        print("Telegram publishing disabled.")
        return

    if not TELEGRAM_TOKEN:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN is missing."
        )

    if not TELEGRAM_CHANNEL:
        raise RuntimeError(
            "TELEGRAM_CHANNEL_ID is missing."
        )

    print("Publishing dossier to Telegram...")

    report_url = (
        f"{SITE_URL}/index.html"
    )

    native_url = (
        f"{SITE_URL}/index-native.html"
    )

    for language in ("en", "native"):

        section = payload[language]

        is_native = language == "native"

        title = html.escape(
            str(section["title"])
        )

        summary = html.escape(
            str(section["executive_summary"])
        )

        analysis = html.escape(
            str(section["technical_analysis"])
        )

        category = html.escape(
            str(payload["category"])
        )

        severity = html.escape(
            str(payload["severity"])
        )

        country = html.escape(
            str(payload["country"])
        )

        region = html.escape(
            str(payload["region"])
        )

        case_id = html.escape(
            str(payload["case_id"])
        )

        output = [
            f"<b>CBRNE WEEKLY OSINT DOSSIER</b>",
            "",
            f"<b>{title}</b>",
            "",
            f"<b>Case:</b> {case_id}",
            f"<b>Domain:</b> {category}",
            f"<b>Severity:</b> {severity}",
            f"<b>Location:</b> {country} / {region}",
            "",
            "<b>EXECUTIVE SUMMARY</b>",
            summary,
            "",
            "<b>TECHNICAL & SAFETY ASSESSMENT</b>",
            analysis,
            "",
            "<b>KEY OSINT FINDINGS</b>",
        ]

        for finding in section["osint_findings"]:

            output.append(
                "• " + html.escape(str(finding))
            )

        output.extend([
            "",
            "<b>CHRONOLOGY</b>",
        ])

        for event in section["timeline"]:

            date = html.escape(
                str(event.get("date", ""))
            )

            description = html.escape(
                str(event.get("event", ""))
            )

            output.append(
                f"• <b>{date}</b> — {description}"
            )

        output.extend([
            "",
            "<b>SOURCES</b>",
        ])

        for source in payload["sources"]:

            source_title = html.escape(
                str(source["title"])
            )

            source_url = html.escape(
                str(source["url"]),
                quote=True,
            )

            output.append(
                f'• <a href="{source_url}">'
                f'{source_title}</a>'
            )

        output.extend([
            "",
            f'<a href="{report_url if not is_native else native_url}">'
            "READ FULL DOSSIER</a>",
            "",
            "<i>Public safety and OSINT analysis only.</i>",
        ])

        message = "\n".join(output)

        chunks = split_telegram_text(message)

        for chunk in chunks:

            telegram_request(
                "sendMessage",
                {
                    "chat_id": TELEGRAM_CHANNEL,
                    "text": chunk,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": True,
                },
            )

    print(
        "English and native-language reports "
        "published to Telegram successfully."
    )


# ============================================================
# MAIN
# ============================================================

def main() -> None:

    now = dt.datetime.now(
        dt.timezone.utc
    )

    case_id, date_range = get_week_stamp(
        now
    )

    print("=" * 60)
    print("WEEKLY CBRNE PIPELINE")
    print(f"Case ID: {case_id}")
    print(f"Period: {date_range}")
    print("=" * 60)

    manifest = load_manifest()

    manifest = archive_previous_issue(
        manifest,
        case_id,
    )

    payload = generate_cbrne_payload(
        case_id,
        date_range,
    )

    render_pages(
        payload,
        manifest,
    )

    save_manifest(
        manifest
    )

    publish_telegram(
        payload
    )

    print("=" * 60)
    print("PIPELINE COMPLETED SUCCESSFULLY")
    print(f"Website: {SITE_URL}/index.html")
    print("=" * 60)


if __name__ == "__main__":

    try:
        main()

    except Exception as exc:

        print(
            f"\nFATAL ERROR: {exc}",
            file=sys.stderr,
        )

        sys.exit(1)
