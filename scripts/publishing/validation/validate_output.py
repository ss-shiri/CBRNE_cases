"""
Output file validation.
"""

import json
from pathlib import Path


def validate_output(output_path):
    """Validate generated output files."""

    path = Path(output_path)

    errors = []

    if not path.exists():
        return False, ["Output file does not exist"]

    if not path.is_file():
        return False, ["Output path is not a file"]

    if path.stat().st_size == 0:
        return False, ["Output file is empty"]

    suffix = path.suffix.lower()

    if suffix == ".json":

        try:
            with path.open("r", encoding="utf-8") as file:
                json.load(file)

        except json.JSONDecodeError:
            errors.append("Invalid JSON output")

    elif suffix == ".md":

        content = path.read_text(encoding="utf-8")

        if len(content.strip()) < 20:
            errors.append("Markdown output is too short")

    elif suffix == ".html":

        content = path.read_text(encoding="utf-8")

        if "<html" not in content.lower():
            errors.append("Invalid HTML structure")

    else:
        errors.append(
            f"Unsupported output format: {suffix}"
        )

    return len(errors) == 0, errors
