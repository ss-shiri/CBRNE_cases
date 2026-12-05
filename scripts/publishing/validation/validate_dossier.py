"""
Dossier structure validation.
"""

REQUIRED_FIELDS = [
    "title",
    "summary",
    "cases",
]


CASE_REQUIRED_FIELDS = [
    "title",
    "date",
    "location",
    "category",
    "description",
]


def validate_dossier(dossier):
    """Validate the structure of a research dossier."""

    errors = []

    if not isinstance(dossier, dict):
        return False, ["Dossier must be a dictionary"]

    for field in REQUIRED_FIELDS:
        if field not in dossier:
            errors.append(f"Missing required field: {field}")

    if errors:
        return False, errors

    if not isinstance(dossier["cases"], list):
        errors.append("'cases' must be a list")
        return False, errors

    for index, case in enumerate(dossier["cases"]):

        if not isinstance(case, dict):
            errors.append(f"Case {index + 1} must be a dictionary")
            continue

        for field in CASE_REQUIRED_FIELDS:

            if field not in case:
                errors.append(
                    f"Case {index + 1}: Missing field '{field}'"
                )

            elif not isinstance(case[field], str) or not case[field].strip():
                errors.append(
                    f"Case {index + 1}: Invalid field '{field}'"
                )

        if "sources" in case and not isinstance(case["sources"], list):
            errors.append(
                f"Case {index + 1}: Sources must be a list"
            )

    return len(errors) == 0, errors
