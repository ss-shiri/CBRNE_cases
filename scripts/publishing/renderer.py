"""
Dossier rendering module.

Converts structured research dossiers into Markdown and HTML.
"""

import json
from pathlib import Path
from datetime import datetime, timezone


def load_dossier(file_path):
    """Load dossier data from a JSON file."""

    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"Dossier not found: {file_path}")

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def render_dossier(dossier, output_format="markdown"):
    """Render a dossier into Markdown or HTML."""

    title = dossier.get("title", "CBRNE Research Dossier")
    summary = dossier.get("summary", "No summary available.")
    cases = dossier.get("cases", [])
    generated_at = datetime.now(timezone.utc).strftime(
        "%Y-%m-%d %H:%M UTC"
    )

    markdown = [
        f"# {title}",
        "",
        f"**Generated:** {generated_at}",
        "",
        "## Executive Summary",
        "",
        summary,
        "",
        "## Documented Cases",
        "",
    ]

    for index, case in enumerate(cases, start=1):

        markdown.extend([
            f"### {index}. {case.get('title', 'Untitled Case')}",
            "",
            f"**Date:** {case.get('date', 'Unknown')}",
            "",
            f"**Location:** {case.get('location', 'Unknown')}",
            "",
            f"**Category:** {case.get('category', 'Unclassified')}",
            "",
            f"**Description:** {case.get('description', 'No description available.')}",
            "",
            f"**Assessment:** {case.get('assessment', 'Not assessed.')}",
            "",
            "#### Sources",
            "",
        ])

        for source in case.get("sources", []):
            markdown.append(
                f"- [{source.get('title', 'Source')}]"
                f"({source.get('url', '')})"
            )

        markdown.append("")

    markdown.extend([
        "---",
        "",
        "## Disclaimer",
        "",
        "This document is intended for research, "
        "public awareness, and defensive analysis.",
        "",
    ])

    content = "\n".join(markdown)

    if output_format == "markdown":
        return content

    if output_format == "html":
        from html import escape

        return (
            "<!DOCTYPE html>"
            "<html><head><meta charset='utf-8'>"
            f"<title>{escape(title)}</title>"
            "</head><body>"
            f"<pre>{escape(content)}</pre>"
            "</body></html>"
        )

    raise ValueError("Unsupported output format")


def save_dossier(dossier, output_path, output_format="markdown"):
    """Render and save dossier."""

    content = render_dossier(dossier, output_format)

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    path.write_text(content, encoding="utf-8")

    return str(path)
