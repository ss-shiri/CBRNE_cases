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


def validate_url(url):
    try:
        parsed = urlparse(url)

        return (
            parsed.scheme == "https"
            and bool(parsed.netloc)
            and not parsed.username
            and not parsed.password
        )
    except Exception:
        return False


def validate_dossier(data):

    required = [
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
    ]

    for field in required:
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

    for language in ["en", "native"]:

        report = data[language]

        for field in [
            "title",
            "executive_summary",
            "technical_analysis",
            "osint_findings",
            "timeline",
        ]:
            if field not in report:
                raise ValueError(
                    f"Missing {language}.{field}"
                )

        if not report["title"].strip():
            raise ValueError("Empty report title.")

        if not report["executive_summary"].strip():
            raise ValueError("Empty executive summary.")

        if not isinstance(
            report["osint_findings"], list
        ):
            raise ValueError("Invalid OSINT findings.")

        if not isinstance(
            report["timeline"], list
        ):
            raise ValueError("Invalid timeline.")

    if len(data["sources"]) < 2:
        raise ValueError("Insufficient sources.")

    seen = set()

    for source in data["sources"]:

        url = source.get("url", "")

        if not validate_url(url):
            raise ValueError(
                f"Invalid source URL: {url}"
            )

        if url in seen:
            raise ValueError(
                "Duplicate source URL."
            )

        seen.add(url)

        if not source.get("title"):
            raise ValueError("Source title missing.")

    return True
