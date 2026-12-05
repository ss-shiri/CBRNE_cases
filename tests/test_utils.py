import json
import pytest

from scripts.publishing.renderer import load_dossier


def test_load_dossier(tmp_path):
    """Test loading a valid JSON dossier."""

    data = {
        "title": "Test Dossier",
        "summary": "Test summary",
        "cases": []
    }

    file_path = tmp_path / "test.json"

    file_path.write_text(
        json.dumps(data),
        encoding="utf-8"
    )

    result = load_dossier(file_path)

    assert result["title"] == "Test Dossier"
    assert result["cases"] == []


def test_load_missing_file():
    """Test missing dossier handling."""

    with pytest.raises(FileNotFoundError):
        load_dossier("missing_dossier.json")


def test_load_invalid_json(tmp_path):
    """Test invalid JSON handling."""

    file_path = tmp_path / "invalid.json"

    file_path.write_text(
        "{invalid json}",
        encoding="utf-8"
    )

    with pytest.raises(json.JSONDecodeError):
        load_dossier(file_path)
