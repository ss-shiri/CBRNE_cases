from __future__ import annotations

import datetime
import json
import logging
import os
import re
import shutil
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from google import genai
from google.genai import types
from jinja2 import Environment, FileSystemLoader, select_autoescape


# ============================================================
# CONFIGURATION
# ============================================================

ROOT_DIR = Path(__file__).resolve().parent.parent

ARCHIVE_DIR = ROOT_DIR / "archive"
TEMPLATES_DIR = ROOT_DIR / "templates"
MANIFEST_PATH = ARCHIVE_DIR / "manifest.json"

INDEX_EN = ROOT_DIR / "index.html"
INDEX_NATIVE = ROOT_DIR / "index-native.html"
ARCHIVE_INDEX = ROOT_DIR / "archive.html"

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()

GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
).strip()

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

MINIMUM_SOURCES = 2


# ============================================================
# LOGGING
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger("CBRNE-DOSSIER")


# ============================================================
# USER INTERFACE LABELS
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
        "No hazardous synthesis or weapon construction instructions."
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
# DATE MANAGEMENT
# ============================================================

def get_week_stamp(
    now: datetime.datetime,
) -> tuple[str, str]:

    iso_year, iso_week, _ = now.isocalendar()

    case_id = f"CASE-{iso_year}-W{iso_week:02d}"

    start_dt = now - datetime.timedelta(days=7)

    date_range = (
        f"{start_dt.strftime('%Y-%m-%d')} "
        f"to {now.strftime('%Y-%m-%d')}"
    )

    return case_id, date_range


# ============================================================
# MANIFEST MANAGEMENT
# ============================================================

def load_manifest() -> list[dict[str, Any]]:

    if not MANIFEST_PATH.exists():
        return []

    try:

        data = json.loads(
            MANIFEST_PATH.read_text(encoding="utf-8")
        )

        if isinstance(data, list):
            return data

        logger.warning("Manifest format is invalid.")

    except (json.JSONDecodeError, OSError) as exc:

        logger.warning("Could not load manifest: %s", exc)

    return []


def save_manifest(
    entries: list[dict[str, Any]],
) -> None:

    ARCHIVE_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = MANIFEST_PATH.with_suffix(".tmp")

    temporary_path.write_text(
        json.dumps(
            entries,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    temporary_path.replace(MANIFEST_PATH)


# ============================================================
# ARCHIVE MANAGEMENT
# ============================================================

def archive_previous_issue(
    manifest: list[dict[str, Any]],
    current_case_id: str,
) -> list[dict[str, Any]]:

    if not INDEX_EN.exists():
        logger.info("No previous English dossier found.")
        return manifest

    html_text = INDEX_EN.read_text(
        encoding="utf-8"
    )

    match = re.search(
        r"<title>\s*(CASE-\d{4}-W\d{2})\s+—\s+(.*?)\s*</title>",
        html_text,
        re.IGNORECASE | re.DOTALL,
    )

    if not match:
        logger.info(
            "Existing page is not a generated dossier."
        )
        return manifest

    previous_case_id = match.group(1).strip()
    previous_title = match.group(2).strip()

    if previous_case_id == current_case_id:
        logger.info("Current dossier already exists.")
        return manifest

    if any(
        item.get("case_id") == previous_case_id
        for item in manifest
    ):
        logger.info("Previous dossier already archived.")
        return manifest

    ARCHIVE_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    english_filename = (
        f"{previous_case_id.lower()}-en.html"
    )

    shutil.copy2(
        INDEX_EN,
        ARCHIVE_DIR / english_filename,
    )

    native_filename = None
    native_code = "native"

    if INDEX_NATIVE.exists():

        native_html = INDEX_NATIVE.read_text(
            encoding="utf-8"
        )

        lang_match = re.search(
            r'<html[^>]*\blang="([^"]+)"',
            native_html,
            re.IGNORECASE,
        )

        if lang_match:
            native_code = lang_match.group(1).strip()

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
            "en_file": english_filename,
            "native_file": native_filename,
            "native_label": native_code.upper(),
        },
    )

    logger.info(
        "Archived previous dossier: %s",
        previous_case_id,
    )

    return manifest


# ============================================================
# JSON PARSING
# ============================================================

def parse_json_safely(
    raw_text: str,
) -> dict[str, Any]:

    cleaned = raw_text.strip()

    if cleaned.startswith("```"):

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

        data = json.loads(cleaned)

    except json.JSONDecodeError as exc:

        raise ValueError(
            f"Gemini returned invalid JSON: {exc}"
        ) from exc

    if not isinstance(data, dict):
        raise ValueError("JSON root must be an object.")

    return data


# ============================================================
# URL VALIDATION
# ============================================================

def validate_source_url(url: str) -> bool:

    if not isinstance(url, str):
        return False

    try:

        parsed = urlparse(url)

        return (
            parsed.scheme in {"http", "https"}
            and bool(parsed.netloc)
            and not parsed.username
            and not parsed.password
        )

    except ValueError:

        return False


# ============================================================
# DOSSIER VALIDATION
# ============================================================

def validate_dossier(
    data: dict[str, Any],
) -> None:

    required_fields = [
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

    for field in required_fields:

        if field not in data:
            raise ValueError(
                f"Missing required field: {field}"
            )

    if data["category"] not in ALLOWED_CATEGORIES:
        raise ValueError("Invalid CBRNE category.")

    if data["severity"] not in ALLOWED_SEVERITIES:
        raise ValueError("Invalid severity.")

    if data["confidence"] not in ALLOWED_CONFIDENCE:
        raise ValueError("Invalid confidence.")

    for language in ("en", "native"):

        section = data[language]

        if not isinstance(section, dict):
            raise ValueError(
                f"Invalid {language} section."
            )

        required = [
            "title",
            "executive_summary",
            "technical_analysis",
            "osint_findings",
            "timeline",
        ]

        for field in required:

            if field not in section:
                raise ValueError(
                    f"Missing {language}.{field}"
                )

        for field in (
            "title",
            "executive_summary",
            "technical_analysis",
        ):

            if not isinstance(section[field], str) or not section[field].strip():
                raise ValueError(
                    f"Invalid {language}.{field}"
                )

        if not isinstance(section["osint_findings"], list):
            raise ValueError(
                f"Invalid {language}.osint_findings"
            )

        if not isinstance(section["timeline"], list):
            raise ValueError(
                f"Invalid {language}.timeline"
            )

        for event in section["timeline"]:

            if not isinstance(event, dict):
                raise ValueError("Invalid timeline entry.")

            if not event.get("date") or not event.get("event"):
                raise ValueError("Incomplete timeline entry.")

    native = data["native"]

    if not isinstance(native.get("ui_labels"), dict):
        raise ValueError("Missing native.ui_labels.")

    if not isinstance(data["sources"], list):
        raise ValueError("Sources must be a list.")

    if len(data["sources"]) < MINIMUM_SOURCES:
        raise ValueError(
            "Insufficient number of sources."
        )

    valid_sources = []

    for source in data["sources"]:

        if not isinstance(source, dict):
            continue

        required_source_fields = [
            "title",
            "url",
            "publisher",
            "language_label",
        ]

        if not all(
            source.get(field)
            for field in required_source_fields
        ):
            continue

        if not validate_source_url(source["url"]):
            continue

        valid_sources.append(source)

    if len(valid_sources) < MINIMUM_SOURCES:
        raise ValueError(
            "Not enough valid source URLs."
        )

    data["sources"] = valid_sources


# ============================================================
# GEMINI RESPONSE SCHEMA
# ============================================================

def build_response_schema() -> types.Schema:

    timeline_item = types.Schema(
        type=types.Type.OBJECT,
        required=["date", "event"],
        properties={
            "date": types.Schema(
                type=types.Type.STRING
            ),
            "event": types.Schema(
                type=types.Type.STRING
            ),
        },
    )

    language_section = types.Schema(
        type=types.Type.OBJECT,
        required=[
            "title",
            "executive_summary",
            "technical_analysis",
            "osint_findings",
            "timeline",
        ],
        properties={
            "title": types.Schema(
                type=types.Type.STRING
            ),
            "executive_summary": types.Schema(
                type=types.Type.STRING
            ),
            "technical_analysis": types.Schema(
                type=types.Type.STRING
            ),
            "osint_findings": types.Schema(
                type=types.Type.ARRAY,
                items=types.Schema(
                    type=types.Type.STRING
                ),
            ),
            "timeline": types.Schema(
                type=types.Type.ARRAY,
                items=timeline_item,
            ),
        },
    )

    ui_labels = types.Schema(
        type=types.Type.OBJECT,
        required=list(NATIVE_UI_FALLBACK.keys())[:-3] + [
            "executive_summary",
            "technical_analysis",
            "osint_findings",
            "timeline",
            "sources_and_docs",
        ],
        properties={
            key: types.Schema(
                type=types.Type.STRING
            )
            for key in NATIVE_UI_FALLBACK
        },
    )

    native_section = types.Schema(
        type=types.Type.OBJECT,
        required=[
            "title",
            "executive_summary",
            "technical_analysis",
            "osint_findings",
            "timeline",
            "ui_labels",
        ],
        properties={
            "title": types.Schema(
                type=types.Type.STRING
            ),
            "executive_summary": types.Schema(
                type=types.Type.STRING
            ),
            "technical_analysis": types.Schema(
                type=types.Type.STRING
            ),
            "osint_findings": types.Schema(
                type=types.Type.ARRAY,
                items=types.Schema(
                    type=types.Type.STRING
                ),
            ),
            "timeline": types.Schema(
                type=types.Type.ARRAY,
                items=timeline_item,
            ),
            "ui_labels": ui_labels,
        },
    )

    source_schema = types.Schema(
        type=types.Type.OBJECT,
        required=[
            "title",
            "url",
            "publisher",
            "language_label",
        ],
        properties={
            "title": types.Schema(
                type=types.Type.STRING
            ),
            "url": types.Schema(
                type=types.Type.STRING
            ),
            "publisher": types.Schema(
                type=types.Type.STRING
            ),
            "language_label": types.Schema(
                type=types.Type.STRING
            ),
        },
    )

    return types.Schema(
        type=types.Type.OBJECT,
        required=[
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
        ],
        properties={
            "category": types.Schema(
                type=types.Type.STRING,
                enum=list(ALLOWED_CATEGORIES),
            ),
            "severity": types.Schema(
                type=types.Type.STRING,
                enum=list(ALLOWED_SEVERITIES),
            ),
            "confidence": types.Schema(
                type=types.Type.STRING,
                enum=list(ALLOWED_CONFIDENCE),
            ),
            "country": types.Schema(
                type=types.Type.STRING
            ),
            "region": types.Schema(
                type=types.Type.STRING
            ),
            "native_lang_code": types.Schema(
                type=types.Type.STRING
            ),
            "native_lang_label": types.Schema(
                type=types.Type.STRING
            ),
            "en": language_section,
            "native": native_section,
            "sources": types.Schema(
                type=types.Type.ARRAY,
                items=source_schema,
            ),
        },
    )


# ============================================================
# GEMINI OSINT GENERATION
# ============================================================

def generate_cbrne_payload(
    case_id: str,
    date_range: str,
) -> dict[str, Any]:

    if not GEMINI_API_KEY:
        raise RuntimeError(
            "GEMINI_API_KEY environment variable is missing."
        )

    if not GEMINI_MODEL:
        raise RuntimeError(
            "GEMINI_MODEL environment variable is empty."
        )

    logger.info(
        "Initializing Gemini model: %s",
        GEMINI_MODEL,
    )

    client = genai.Client(
        api_key=GEMINI_API_KEY
    )

    prompt = f"""
You are a professional open-source intelligence analyst
specializing in CBRNE safety, public health, environmental
monitoring, regulatory incidents and international security.

REPORT PERIOD:
{date_range}

CASE ID:
{case_id}

RESEARCH REQUIREMENTS:

1. Search current publicly available reporting covering
   the specified seven-day period.

2. Prioritize primary sources:
   IAEA, OPCW, WHO, CDC, national regulators,
   government agencies and recognized scientific institutions.

3. Use reputable independent news organizations
   for corroboration.

4. Select ONE significant and well-documented CBRNE
   development.

5. Do not invent incidents, dates, quotations,
   statistics, source titles or URLs.

6. Clearly distinguish confirmed facts from allegations,
   preliminary reports and unverified claims.

7. Do not provide actionable hazardous-agent synthesis,
   weapon construction, attack procedures or operational
   instructions.

8. Keep the assessment focused on public safety,
   environmental impact, public health, governance,
   regulatory response and monitoring.

9. Identify the main country and jurisdiction.

10. Identify the primary reporting language using
    an ISO 639-1 language code.

11. Produce TWO complete versions:
    - English
    - The primary reporting language of the event.

12. Translate the native-language interface labels.

13. Every source must have a real URL obtained through
    the search tool during this research.

14. Do not manufacture citations.

15. If reliable evidence is insufficient, report the
    uncertainty rather than inventing a significant event.

Return the requested structured JSON.
"""

    logger.info("Starting OSINT research.")

    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            tools=[
                {"google_search": {}}
            ],
            response_mime_type="application/json",
            response_schema=build_response_schema(),
            temperature=0.2,
        ),
    )

    if not response.text:
        raise RuntimeError(
            "Gemini returned an empty response."
        )

    data = parse_json_safely(response.text)

    validate_dossier(data)

    data["case_id"] = case_id
    data["date_range"] = date_range

    logger.info(
        "Dossier successfully generated and validated."
    )

    return data


# ============================================================
# HTML RENDERING
# ============================================================

def render_pages(
    payload: dict[str, Any],
    manifest: list[dict[str, Any]],
) -> None:

    if not TEMPLATES_DIR.exists():
        raise FileNotFoundError(
            f"Templates directory missing: {TEMPLATES_DIR}"
        )

    template_path = TEMPLATES_DIR / "dossier.html"

    if not template_path.exists():
        raise FileNotFoundError(
            f"Missing HTML template: {template_path}"
        )

    env = Environment(
        loader=FileSystemLoader(
            str(TEMPLATES_DIR)
        ),
        autoescape=select_autoescape(
            ["html", "xml"]
        ),
    )

    template = env.get_template(
        "dossier.html"
    )

    native_code = (
        payload.get("native_lang_code") or "en"
    ).lower().strip()

    native_label = (
        payload.get("native_lang_label") or native_code.upper()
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

    # ENGLISH PAGE

    en_data = payload["en"]

    en_html = template.render(
        **common_ctx,
        lang_code="en",
        text_dir="ltr",
        active_variant="en",
        title=en_data["title"],
        executive_summary=en_data["executive_summary"],
        technical_analysis=en_data["technical_analysis"],
        osint_findings=en_data["osint_findings"],
        timeline=en_data["timeline"],
        ui=EN_UI,
    )

    INDEX_EN.write_text(
        en_html,
        encoding="utf-8",
    )

    # NATIVE LANGUAGE PAGE

    native_data = payload["native"]

    native_ui = {
        **NATIVE_UI_FALLBACK,
        **native_data.get("ui_labels", {}),
    }

    native_html = template.render(
        **common_ctx,
        lang_code=native_code,
        text_dir=native_dir,
        active_variant="native",
        title=native_data["title"],
        executive_summary=native_data["executive_summary"],
        technical_analysis=native_data["technical_analysis"],
        osint_findings=native_data["osint_findings"],
        timeline=native_data["timeline"],
        ui=native_ui,
    )

    INDEX_NATIVE.write_text(
        native_html,
        encoding="utf-8",
    )

    # ARCHIVE INDEX

    updated_manifest = [
        entry
        for entry in manifest
        if entry.get("case_id") != payload["case_id"]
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

    logger.info("HTML pages successfully generated.")


# ============================================================
# MAIN PIPELINE
# ============================================================

def main() -> None:

    logger.info("=" * 60)
    logger.info("CBRNE WEEKLY INTELLIGENCE PIPELINE")
    logger.info("=" * 60)

    now = datetime.datetime.now(
        datetime.timezone.utc
    )

    case_id, date_range = get_week_stamp(now)

    logger.info("Case ID: %s", case_id)
    logger.info("Reporting period: %s", date_range)
    logger.info("Model: %s", GEMINI_MODEL)

    ARCHIVE_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    manifest = load_manifest()

    # Avoid unnecessary regeneration of an existing case.
    if INDEX_EN.exists():

        current_html = INDEX_EN.read_text(
            encoding="utf-8"
        )

        if case_id in current_html:

            logger.info(
                "This week's dossier already exists."
            )

            return

    # Generate and validate before modifying published pages.
    payload = generate_cbrne_payload(
        case_id,
        date_range,
    )

    # Archive previous issue.
    manifest = archive_previous_issue(
        manifest,
        case_id,
    )

    # Render website.
    render_pages(
        payload,
        manifest,
    )

    # Save archive manifest.
    save_manifest(manifest)

    # Save machine-readable latest report.
    latest_path = ROOT_DIR / "latest.json"

    temporary_path = latest_path.with_suffix(".tmp")

    temporary_path.write_text(
        json.dumps(
            payload,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    temporary_path.replace(latest_path)

    logger.info("=" * 60)
    logger.info("DOSSIER BUILD COMPLETED SUCCESSFULLY")
    logger.info("Case: %s", case_id)
    logger.info("=" * 60)


if __name__ == "__main__":

    try:
        main()

    except Exception:

        logger.exception(
            "CBRNE pipeline failed."
        )

        raise
