"""
Source metadata validation.
"""

from urllib.parse import urlparse


def validate_source(source):
    """Validate a single source."""

    errors = []

    if not isinstance(source, dict):
        return False, ["Source must be a dictionary"]

    required_fields = ["title", "url"]

    for field in required_fields:
        if not source.get(field):
            errors.append(f"Missing source field: {field}")

    url = source.get("url", "")

    if url:
        try:
            parsed = urlparse(url)

            if parsed.scheme not in ("http", "https"):
                errors.append("Invalid URL scheme")

            if not parsed.netloc:
                errors.append("Invalid URL hostname")

        except ValueError:
            errors.append("Malformed URL")

    return len(errors) == 0, errors


def validate_sources(dossier):
    """Validate all sources in a dossier."""

    errors = []

    cases = dossier.get("cases", [])

    for case_index, case in enumerate(cases, start=1):

        sources = case.get("sources", [])

        if not sources:
            errors.append(
                f"Case {case_index}: No sources provided"
            )
            continue

        for source_index, source in enumerate(sources, start=1):

            valid, source_errors = validate_source(source)

            if not valid:
                for error in source_errors:
                    errors.append(
                        f"Case {case_index}, "
                        f"Source {source_index}: {error}"
                    )

    return len(errors) == 0, errors
