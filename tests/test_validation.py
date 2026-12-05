from scripts.publishing.validation.validate_dossier import (
    validate_dossier
)

from scripts.publishing.validation.validate_sources import (
    validate_sources
)


def test_valid_dossier():
    """Test a valid dossier."""

    dossier = {
        "title": "CBRNE Research Report",
        "summary": "Research summary",
        "cases": [
            {
                "title": "Documented Case",
                "date": "2026-01-01",
                "location": "Example Location",
                "category": "Historical Documentation",
                "description": "Publicly documented information.",
                "sources": [
                    {
                        "title": "Example Source",
                        "url": "https://example.org"
                    }
                ]
            }
        ]
    }

    valid, errors = validate_dossier(dossier)

    assert valid is True
    assert errors == []


def test_missing_required_fields():
    """Test missing dossier fields."""

    dossier = {
        "title": "Incomplete Report"
    }

    valid, errors = validate_dossier(dossier)

    assert valid is False
    assert len(errors) > 0


def test_invalid_case_structure():
    """Test invalid case structure."""

    dossier = {
        "title": "Test Report",
        "summary": "Test",
        "cases": [
            {
                "title": "Incomplete Case"
            }
        ]
    }

    valid, errors = validate_dossier(dossier)

    assert valid is False
    assert len(errors) > 0


def test_source_validation():
    """Test source validation."""

    dossier = {
        "cases": [
            {
                "sources": [
                    {
                        "title": "Valid Source",
                        "url": "https://example.org"
                    }
                ]
            }
        ]
    }

    valid, errors = validate_sources(dossier)

    assert valid is True
    assert errors == []
