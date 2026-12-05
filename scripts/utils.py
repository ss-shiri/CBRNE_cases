from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import tempfile

from pathlib import Path
from typing import Any, TypeVar


T = TypeVar("T")


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def weekly_identity(
    now: dt.datetime | None = None,
) -> tuple[str, str]:
    """
    Return a deterministic ISO-week identity and reporting period.

    Reporting periods run from Monday 00:00 UTC through
    Sunday 23:59:59 UTC.
    """

    current = now or utc_now()

    if current.tzinfo is None:
        raise ValueError(
            "The supplied datetime must be timezone-aware."
        )

    current = current.astimezone(dt.timezone.utc)

    iso_year, iso_week, _ = current.isocalendar()

    monday = (
        current.replace(
            hour=0,
            minute=0,
            second=0,
            microsecond=0,
        )
        - dt.timedelta(days=current.weekday())
    )

    sunday = monday + dt.timedelta(days=6)

    case_id = f"CASE-{iso_year}-W{iso_week:02d}"

    date_range = (
        f"{monday:%Y-%m-%d} to {sunday:%Y-%m-%d}"
    )

    return case_id, date_range


def validate_case_id(case_id: str) -> bool:
    if not isinstance(case_id, str):
        return False

    match = re.fullmatch(
        r"CASE-(\d{4})-W(\d{2})",
        case_id,
    )

    if not match:
        return False

    year = int(match.group(1))
    week = int(match.group(2))

    try:
        dt.date.fromisocalendar(year, week, 1)
        return True
    except ValueError:
        return False


def read_json(
    path: Path,
    default: T,
) -> Any | T:
    try:
        return json.loads(
            path.read_text(encoding="utf-8")
        )
    except (OSError, json.JSONDecodeError):
        return default


def atomic_write_text(
    path: Path,
    content: str,
) -> None:
    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:

            temporary_path = Path(
                temporary_file.name
            )

            temporary_file.write(content)
            temporary_file.flush()
            os.fsync(temporary_file.fileno())

        temporary_path.replace(path)

    finally:
        if (
            temporary_path is not None
            and temporary_path.exists()
        ):
            temporary_path.unlink()


def write_json(
    path: Path,
    data: Any,
) -> None:
    serialized = json.dumps(
        data,
        ensure_ascii=False,
        indent=2,
        allow_nan=False,
    )

    atomic_write_text(
        path,
        serialized + "\n",
    )


def content_hash(data: Any) -> str:
    canonical = json.dumps(
        data,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )

    return hashlib.sha256(
        canonical.encode("utf-8")
    ).hexdigest()


def normalize_text(value: Any) -> str:
    if not isinstance(value, str):
        return ""

    return " ".join(value.split()).strip()


def unique_strings(
    values: list[str],
) -> list[str]:
    result = []
    seen = set()

    for value in values:
        normalized = normalize_text(value)

        if not normalized:
            continue

        key = normalized.casefold()

        if key not in seen:
            seen.add(key)
            result.append(normalized)

    return result


def ensure_directory(path: Path) -> None:
    path.mkdir(
        parents=True,
        exist_ok=True,
    )
