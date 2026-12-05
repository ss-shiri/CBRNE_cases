import pytest

from scripts.validate_dossier import validate_dossier


def valid_report():

    return {
        "case_id": "CASE-2026-W49",
        "date_range": "2026-11-30 to 2026-12-07",
        "category": "Radiological",
        "severity": "Moderate",
        "confidence": "High",
        "country": "Example",
        "region": "Example Region",
        "native_lang_code": "en",
        "en": {
            "title": "Test",
            "executive_summary": "Test summary",
            "technical_analysis": "Test analysis",
            "osint_findings": ["Finding"],
            "timeline": [],
        },
        "native": {
            "title": "Test",
            "executive_summary": "Test summary",
            "technical_analysis": "Test analysis",
            "osint_findings": ["Finding"],
            "timeline": [],
        },
        "sources": [
            {
                "title": "Source One",
                "url": "https://example.com/one",
            },
            {
                "title": "Source Two",
                "url": "https://example.org/two",
            },
        ],
    }


def test_valid_report():

    assert validate_dossier(
        valid_report()
    )


def test_invalid_severity():

    data = valid_report()

    data["severity"] = "Unknown"

    with pytest.raises(ValueError):

        validate_dossier(data)


def test_missing_sources():

    data = valid_report()

    data["sources"] = []

    with pytest.raises(ValueError):

        validate_dossier(data)
