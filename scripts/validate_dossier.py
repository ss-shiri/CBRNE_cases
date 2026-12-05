import re
from datetime import date
from urllib.parse import urlparse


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

REQUIRED_REPORT_FIELDS = (
    "title",
    "executive_summary",
    "technical_analysis",
    "osint_findings",
    "timeline",
)

REQUIRED_NATIVE_LABELS = (
    "executive_summary",
    "technical_analysis",
    "osint_findings",
    "timeline",
    "sources_and_docs",
)


def _require_nonempty_string(value, field_name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string.")


def _validate_iso_date(value, field_name):
    _require_nonempty_string(value, field_name)

    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(
            f"{field_name} must be a valid ISO date (YYYY-MM-DD)."
        ) from exc

    # Reject non-canonical formats accepted by some Python versions.
    if parsed.isoformat() != value:
        raise ValueError(
            f"{field_name} must use the YYYY-MM-DD format."
        )

    return parsed


def validate_url(url):
    """Return True only for a well-formed HTTPS URL without credentials."""
    if not isinstance(url, str) or not url.strip():
        return False

    if any(character.isspace() for character in url):
        return False

    try:
        parsed = urlparse(url.strip())

        # Accessing .port also detects malformed port values.
        _ = parsed.port

        return (
            parsed.scheme.lower() == "https"
            and bool(parsed.hostname)
            and parsed.username is None
            and parsed.password is None
        )
    except (TypeError, ValueError):
        return False


def _validate_report(report, language):
    if not isinstance(report, dict):
        raise ValueError(f"{language} report must be an object.")

    for field in REQUIRED_REPORT_FIELDS:
        if field not in report:
            raise ValueError(f"Missing {language}.{field}.")

    for field in (
        "title",
        "executive_summary",
        "technical_analysis",
    ):
        _require_nonempty_string(
            report[field],
            f"{language}.{field}"
        )

    findings = report["osint_findings"]
    if (
        not isinstance(findings, list)
        or not findings
        or not all(
            isinstance(item, str) and item.strip()
            for item in findings
        )
    ):
        raise ValueError(
            f"{language}.osint_findings must be a non-empty "
            "list of non-empty strings."
        )

    timeline = report["timeline"]
    if not isinstance(timeline, list):
        raise ValueError(f"{language}.timeline must be a list.")

    for index, item in enumerate(timeline):
        item_name = f"{language}.timeline[{index}]"

        if not isinstance(item, dict):
            raise ValueError(f"{item_name} must be an object.")

        event_date = _validate_iso_date(
            item.get("date"),
            f"{item_name}.date"
        )
        _require_nonempty_string(
            item.get("event"),
            f"{item_name}.event"
        )

    if language == "native":
        labels = report.get("ui_labels")
        if not isinstance(labels, dict):
            raise ValueError("native.ui_labels must be an object.")

        for label in REQUIRED_NATIVE_LABELS:
            _require_nonempty_string(
                labels.get(label),
                f"native.ui_labels.{label}"
            )


def validate_dossier(data):
    if not isinstance(data, dict):
        raise ValueError("Dossier must be a JSON object.")

    required_fields = (
        "case_id",
        "date_range",
        "category",
        "severity",
        "confidence",
        "country",
        "region",
        "native_lang_code",
        "en",
        "native",
        "sources",
    )

    for field in required_fields:
        if field not in data:
            raise ValueError(f"Missing required field: {field}")

    case_id = data["case_id"]
    if (
        not isinstance(case_id, str)
        or not re.fullmatch(r"CASE-\d{4}-W\d{2}", case_id)
    ):
        raise ValueError(
            "case_id must use the format CASE-YYYY-Www."
        )

    date_range = data["date_range"]
    if not isinstance(date_range, str):
        raise ValueError("date_range must be a string.")

    match = re.fullmatch(
        r"(\d{4}-\d{2}-\d{2}) to (\d{4}-\d{2}-\d{2})",
        date_range.strip()
    )
    if not match:
        raise ValueError(
            "date_range must use the format "
            "'YYYY-MM-DD to YYYY-MM-DD'."
        )

    start_date = _validate_iso_date(match.group(1), "date_range start")
    end_date = _validate_iso_date(match.group(2), "date_range end")

    if start_date > end_date:
        raise ValueError("date_range start must not be after its end.")

    if data["category"] not in ALLOWED_CATEGORIES:
        raise ValueError("Invalid CBRNE category.")

    if data["severity"] not in ALLOWED_SEVERITIES:
        raise ValueError("Invalid severity.")

    if data["confidence"] not in ALLOWED_CONFIDENCE:
        raise ValueError("Invalid confidence.")

    for field in ("country", "region", "native_lang_code"):
        _require_nonempty_string(data[field], field)

    if not re.fullmatch(
        r"[a-zA-Z]{2,3}",
        data["native_lang_code"].strip()
    ):
        raise ValueError(
            "native_lang_code must be a 2- or 3-letter language code."
        )

    _validate_report(data["en"], "en")
    _validate_report(data["native"], "native")

    sources = data["sources"]
    if not isinstance(sources, list):
        raise ValueError("sources must be a list.")

    if len(sources) < 2:
        raise ValueError("At least two sources are required.")

    seen_urls = set()

    for index, source in enumerate(sources):
        source_name = f"sources[{index}]"

        if not isinstance(source, dict):
            raise ValueError(f"{source_name} must be an object.")

        url = source.get("url")
        if not validate_url(url):
            raise ValueError(
                f"{source_name}.url must be a valid HTTPS URL."
            )

        normalized_url = url.strip()
        if normalized_url in seen_urls:
            raise ValueError(
                f"Duplicate source URL: {normalized_url}"
            )
        seen_urls.add(normalized_url)

        _require_nonempty_string(
            source.get("title"),
            f"{source_name}.title"
        )

        _require_nonempty_string(
            source.get("publisher"),
            f"{source_name}.publisher"
        )

    return True
