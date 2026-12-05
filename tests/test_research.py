from scripts.publishing.validation.validate_sources import (
    validate_source,
    validate_sources
)


def test_valid_source():
    """Test a valid research source."""

    source = {
        "title": "Example Research Source",
        "url": "https://example.org/research"
    }

    valid, errors = validate_source(source)

    assert valid is True
    assert errors == []


def test_invalid_source():
    """Test an invalid research source."""

    source = {
        "title": "",
        "url": "invalid-url"
    }

    valid, errors = validate_source(source)

    assert valid is False
    assert len(errors) > 0


def test_dossier_sources():
    """Test source validation inside a dossier."""

    dossier = {
        "cases": [
            {
                "title": "Example Case",
                "sources": [
                    {
                        "title": "Research Source",
                        "url": "https://example.org"
                    }
                ]
            }
        ]
    }

    valid, errors = validate_sources(dossier)

    assert valid is True
    assert errors == []


def test_missing_sources():
    """Test dossier without sources."""

    dossier = {
        "cases": [
            {
                "title": "Example Case",
                "sources": []
            }
        ]
    }

    valid, errors = validate_sources(dossier)

    assert valid is False
    assert len(errors) > 0
