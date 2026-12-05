import json
import datetime
import hashlib

from pathlib import Path
from typing import Any


def utc_now():
    return datetime.datetime.now(
        datetime.timezone.utc
    )


def weekly_identity():
    now = utc_now()

    year, week, _ = now.isocalendar()

    case_id = f"CASE-{year}-W{week:02d}"

    start = now - datetime.timedelta(days=7)

    date_range = (
        f"{start.strftime('%Y-%m-%d')} "
        f"to {now.strftime('%Y-%m-%d')}"
    )

    return case_id, date_range


def read_json(path: Path, default: Any):
    if not path.exists():
        return default

    try:
        return json.loads(
            path.read_text(encoding="utf-8")
        )
    except (json.JSONDecodeError, OSError):
        return default


def write_json(path: Path, data: Any):
    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temp = path.with_suffix(
        path.suffix + ".tmp"
    )

    temp.write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    temp.replace(path)


def content_hash(data):
    raw = json.dumps(
        data,
        sort_keys=True,
        ensure_ascii=False
    )

    return hashlib.sha256(
        raw.encode("utf-8")
    ).hexdigest()
