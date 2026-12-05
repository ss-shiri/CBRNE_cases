from scripts.publishing.renderer import (
    render_dossier,
    save_dossier
)

from scripts.publishing.validation.validate_output import (
    validate_output
)


def sample_dossier():

    return {
        "title": "CBRNE Research Report",
        "summary": "A public safety research report.",
        "cases": [
            {
                "title": "Documented Case",
                "date": "2026-01-01",
                "location": "Example Location",
                "category": "Historical Documentation",
                "description": "Documented public information.",
                "assessment": "Evidence-based assessment.",
                "sources": [
                    {
                        "title": "Example Source",
                        "url": "https://example.org"
                    }
                ]
            }
        ]
    }


def test_markdown_rendering():

    dossier = sample_dossier()

    output = render_dossier(
        dossier,
        output_format="markdown"
    )

    assert "# CBRNE Research Report" in output
    assert "Executive Summary" in output
    assert "Documented Case" in output


def test_html_rendering():

    dossier = sample_dossier()

    output = render_dossier(
        dossier,
        output_format="html"
    )

    assert "<html>" in output
    assert "CBRNE Research Report" in output


def test_unsupported_format():

    dossier = sample_dossier()

    try:
        render_dossier(
            dossier,
            output_format="pdf"
        )

        assert False

    except ValueError:
        assert True


def test_save_and_validate_output(tmp_path):

    dossier = sample_dossier()

    output_path = tmp_path / "report.md"

    save_dossier(
        dossier,
        output_path,
        output_format="markdown"
    )

    valid, errors = validate_output(output_path)

    assert valid is True
    assert errors == []
