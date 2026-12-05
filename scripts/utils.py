from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import tempfile

from pathlib import Path
from typing import Any, TypeVar


T = TypeVar("T")


def utc_now() -> dt.datetime:
    """Return the current UTC time as a timezone-aware datetime."""
    return dt.datetime.now(dt.timezone.utc)


def weekly_identity(
    now: dt.datetime | None = None
) -> tuple[str, str]:
    """
    Return the ISO-week case ID and a seven-day reporting period.

    The optional `now` parameter makes this function easier to test.
    """
    current = now or utc_now()

    if current.tzinfo is None:
        raise ValueError("now must be timezone-aware.")

    current = current.astimezone(dt.timezone.utc)
    year, week, _ = current.isocalendar()

    case_id = f"CASE-{year}-W{week:02d}"
    start = current - dt.timedelta(days=7)

    date_range = (
        f"{start:%Y-%m-%d} to {current:%Y-%m-%d}"
    )

    return case_id, date_range


def read_json(path: Path, default: T) -> Any | T:
    """Read JSON from a file, returning `default` if unavailable or invalid."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return default


def write_json(path: Path, data: Any) -> None:
    """Write JSON atomically, replacing the destination only after success."""
    path.parent.mkdir(parents=True, exist_ok=True)

    temp_path: Path | None = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False
        ) as temp_file:
            temp_path = Path(temp_file.name)
            json.dump(
                data,
                temp_file,
                ensure_ascii=False,
                indent=2,
                allow_nan=False
            )
            temp_file.write("\n")
            temp_file.flush()
            os.fsync(temp_file.fileno())

        temp_path.replace(path)

    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


def content_hash(data: Any) -> str:
    """Return a deterministic SHA-256 hash of JSON-serializable data."""
    try:
        canonical_json = json.dumps(
            data,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False
        )
    except (TypeError, ValueError) as exc:
        raise ValueError(
            "Data must be valid JSON-serializable content."
        ) from exc

    return hashlib.sha256(
        canonical_json.encode("utf-8")
    ).hexdigest()
