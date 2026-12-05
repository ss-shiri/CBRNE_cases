from __future__ import annotations

import datetime as dt
import html
import json
import re
import shutil
import sys
import tempfile

from pathlib import Path
from urllib.parse import urlparse

from generate_content import generate_report
from utils import read_json, weekly_identity, write_json
from validate_dossier import validate_dossier


ROOT = Path(__file__).resolve().parent.parent

ARCHIVE_DIR = ROOT / "archive"
MANIFEST_FILE = ARCHIVE_DIR / "manifest.json"

INDEX_EN = ROOT / "index.html"
INDEX_NATIVE = ROOT / "index-native.html"
ARCHIVE_HTML = ROOT / "archive.html"
LATEST_JSON = ROOT / "latest.json"

RTL_LANGUAGES = {
    "fa",
    "ar",
    "he",
    "ur",
    "ps",
    "dv",
}


def log(message: str) -> None:
    print(f"[CBRNE] {message}", flush=True)


def escape(value) -> str:
    """Escape dynamic content before inserting it into HTML."""
    return html.escape(str(value or ""), quote=True)


def atomic_write_text(path: Path, content: str) -> None:
    """Atomically write UTF-8 text to a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            temporary_file.write(content)
            temporary_file.flush()

        temporary_path.replace(path)

    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def safe_source_url(value) -> str | None:
    """Accept only HTTPS source URLs without embedded credentials."""
    if not isinstance(value, str) or not value.strip():
        return None

    url = value.strip()

    try:
        parsed = urlparse(url)
        # Accessing port validates malformed port numbers.
        _ = parsed.port
    except (TypeError, ValueError):
        return None

    if (
        parsed.scheme.lower() != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
    ):
        return None

    return url


def localized_label(
    report: dict,
    key: str,
    fallback: str,
    native: bool,
) -> str:
    if native:
        labels = report.get("ui_labels", {})
        if isinstance(labels, dict):
            value = labels.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()

    return fallback


def render_report(data: dict, language: str) -> str:
    if language not in ("en", "native"):
        raise ValueError(f"Unsupported report language: {language}")

    report = data.get(language)
    if not isinstance(report, dict):
        raise ValueError(f"Missing or invalid {language} report.")

    native = language == "native"
    language_code = (
        str(data.get("native_lang_code", "en")).lower()
        if native
        else "en"
    )
    direction = (
        "rtl"
        if language_code in RTL_LANGUAGES
        else "ltr"
    )

    headings = {
        "summary": localized_label(
            report,
            "executive_summary",
            "Executive Summary",
            native,
        ),
        "analysis": localized_label(
            report,
            "technical_analysis",
            "Technical & Safety Assessment",
            native,
        ),
        "findings": localized_label(
            report,
            "osint_findings",
            "Key OSINT Findings",
            native,
        ),
        "timeline": localized_label(
            report,
            "timeline",
            "Chronology",
            native,
        ),
        "sources": localized_label(
            report,
            "sources_and_docs",
            "Verified Sources",
            native,
        ),
    }

    findings = report.get("osint_findings", [])
    if not isinstance(findings, list):
        findings = []

    findings_html = "\n".join(
        f"<li>{escape(item)}</li>"
        for item in findings
        if isinstance(item, str) and item.strip()
    )

    timeline = report.get("timeline", [])
    if not isinstance(timeline, list):
        timeline = []

    timeline_html_parts = []
    for item in timeline:
        if not isinstance(item, dict):
            continue

        event_date = escape(item.get("date", ""))
        event = escape(item.get("event", ""))

        if event_date or event:
            timeline_html_parts.append(
                "<li>"
                f"<strong>{event_date}</strong>"
                f" — {event}"
                "</li>"
            )

    sources = data.get("sources", [])
    if not isinstance(sources, list):
        sources = []

    source_html_parts = []
    for source in sources:
        if not isinstance(source, dict):
            continue

        url = safe_source_url(source.get("url"))
        if not url:
            continue

        title = escape(source.get("title", "Source"))
        publisher = escape(source.get("publisher", ""))

        source_html_parts.append(
            '<li><a href="'
            f'{escape(url)}'
            '" target="_blank" rel="noopener noreferrer">'
            f"{title}</a>"
            f"{' — ' + publisher if publisher else ''}"
            "</li>"
        )

    summary = escape(report.get("executive_summary", ""))
    analysis = escape(report.get("technical_analysis", ""))
    title = escape(report.get("title", "Untitled report"))

    case_id = escape(data.get("case_id", ""))
    date_range = escape(data.get("date_range", ""))
    category = escape(data.get("category", ""))
    severity = escape(data.get("severity", ""))
    confidence = escape(data.get("confidence", ""))
    country = escape(data.get("country", ""))
    region = escape(data.get("region", ""))

    page_title = f"{case_id} — {title}"

    return f"""<!DOCTYPE html>
<html lang="{escape(language_code)}" dir="{direction}">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="index,follow">
  <meta name="description" content="{summary[:300]}">
  <title>{page_title}</title>
  <link rel="stylesheet" href="assets/css/style.css">
</head>
<body>
  <div class="container">
    <header>
      <div class="brand">CBRNE INTELLIGENCE</div>
      <nav>
        <a href="index.html">English</a>
        <a href="index-native.html">Native</a>
        <a href="archive.html">Archive</a>
      </nav>
    </header>

    <main>
      <section class="hero">
        <div class="badge">WEEKLY OSINT DOSSIER</div>
        <h1>{title}</h1>
        <p class="case">{case_id}</p>
        <p>{date_range}</p>
      </section>

      <section class="metadata">
        <div>
          <label>{escape(localized_label(report, "domain", "Domain", native))}</label>
          <strong>{category}</strong>
        </div>
        <div>
          <label>{escape(localized_label(report, "severity", "Severity", native))}</label>
          <strong class="severity">{severity}</strong>
        </div>
        <div>
          <label>{escape(localized_label(report, "confidence", "Confidence", native))}</label>
          <strong>{confidence}</strong>
        </div>
        <div>
          <label>{escape(localized_label(report, "location", "Location", native))}</label>
          <strong>{country} — {region}</strong>
        </div>
      </section>

      <section class="content">
        <h2>{escape(headings["summary"])}</h2>
        <p>{summary}</p>

        <h2>{escape(headings["analysis"])}</h2>
        <p>{analysis}</p>

        <h2>{escape(headings["findings"])}</h2>
        <ul>
          {findings_html}
        </ul>

        <h2>{escape(headings["timeline"])}</h2>
        <div class="timeline">
          <ul>
            {"".join(timeline_html_parts)}
          </ul>
        </div>

        <h2>{escape(headings["sources"])}</h2>
        <ol class="sources">
          {"".join(source_html_parts)}
        </ol>
      </section>
    </main>

    <footer>
      <p>CBRNE Intelligence — Public Safety &amp; OSINT Monitoring</p>
      <p>Generated: {escape(data.get("generated_at", ""))}</p>
      <p>Analytical publication. Not an official incident notification.</p>
    </footer>
  </div>
</body>
</html>
"""


def render_archive(manifest: list) -> str:
    entries_html = []

    for entry in manifest:
        if not isinstance(entry, dict):
            continue

        case_id = str(entry.get("case_id", ""))
        if not re.fullmatch(r"CASE-\d{4}-W\d{2}", case_id):
            continue

        english_file = str(entry.get("en_file", ""))
        native_file = str(entry.get("native_file", ""))

        expected_en = f"{case_id.lower()}-en.html"
        expected_native = f"{case_id.lower()}-native.html"

        # Only allow the expected filenames; do not render arbitrary paths.
        if english_file != expected_en:
            continue
        if native_file != expected_native:
            continue

        title = escape(entry.get("title_en", "Untitled report"))
        country = escape(entry.get("country", ""))
        category = escape(entry.get("category", ""))
        date_range = escape(entry.get("date_range", ""))

        entries_html.append(
            f"""
      <article class="archive-item">
        <h2>{escape(case_id)}</h2>
        <h3>{title}</h3>
        <p>{country}{' — ' if country and category else ''}{category}</p>
        <p>{date_range}</p>
        <a href="archive/{escape(english_file)}">English report</a>
        |
        <a href="archive/{escape(native_file)}">Native report</a>
      </article>
"""
        )

    content = (
        "\n".join(entries_html)
        if entries_html
        else "<p>No archived reports available.</p>"
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="index,follow">
  <title>CBRNE Intelligence — Archive</title>
  <link rel="stylesheet" href="assets/css/style.css">
</head>
<body>
  <div class="container">
    <header>
      <div class="brand">CBRNE INTELLIGENCE</div>
      <nav>
        <a href="index.html">Current report</a>
        <a href="archive.html">Archive</a>
        <a href="index-native.html">Native</a>
      </nav>
    </header>

    <main>
      <section class="hero">
        <div class="badge">REPORT REPOSITORY</div>
        <h1>Weekly OSINT Archive</h1>
        <p>Historical CBRNE public-safety dossiers.</p>
      </section>

      <section class="content">
        {content}
      </section>
    </main>

    <footer>
      <p>CBRNE Intelligence — Public Safety &amp; OSINT Monitoring</p>
    </footer>
  </div>
</body>
</html>
"""


def archive_previous_report(old_data: dict) -> list:
    manifest = read_json(MANIFEST_FILE, [])

    if not isinstance(manifest, list):
        manifest = []

    old_case_id = old_data.get("case_id")
    if not isinstance(old_case_id, str) or not re.fullmatch(
        r"CASE-\d{4}-W\d{2}",
        old_case_id,
    ):
        return manifest

    if any(
        isinstance(entry, dict)
        and entry.get("case_id") == old_case_id
        for entry in manifest
    ):
        return manifest

    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)

    archived_files = {
        "en": ARCHIVE_DIR / f"{old_case_id.lower()}-en.html",
        "native": ARCHIVE_DIR / f"{old_case_id.lower()}-native.html",
    }

    current_files = {
        "en": INDEX_EN,
        "native": INDEX_NATIVE,
    }

    for language, destination in archived_files.items():
        current = current_files[language]
        if current.is_file() and not destination.exists():
            shutil.copy2(current, destination)

    english_report = old_data.get("en", {})
    english_title = (
        english_report.get("title", "Untitled report")
        if isinstance(english_report, dict)
        else "Untitled report"
    )

    manifest.insert(
        0,
        {
            "case_id": old_case_id,
            "date_range": old_data.get("date_range", ""),
            "category": old_data.get("category", "CBRNE"),
            "country": old_data.get("country", ""),
            "title_en": english_title,
            "en_file": archived_files["en"].name,
            "native_file": archived_files["native"].name,
        },
    )

    return manifest


def main() -> None:
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)

    if not MANIFEST_FILE.exists():
        write_json(MANIFEST_FILE, [])

    case_id, date_range = weekly_identity()
    log(f"Starting {case_id}")

    old_data = read_json(LATEST_JSON, {})
    if not isinstance(old_data, dict):
        old_data = {}

    # Avoid regenerating the same weekly dossier on a repeated run.
    if (
        old_data.get("case_id") == case_id
        and INDEX_EN.is_file()
        and INDEX_NATIVE.is_file()
    ):
        log(
            "This weekly dossier already exists; "
            "keeping the existing report."
        )
        return

    log("Generating report through OpenRouter.")
    data = generate_report(case_id, date_range)

    if not isinstance(data, dict):
        raise RuntimeError(
            "The report generator did not return an object."
        )

    data["case_id"] = case_id
    data["date_range"] = date_range
    data["generated_at"] = (
        dt.datetime.now(dt.timezone.utc)
        .replace(microsecond=0)
        .isoformat()
    )

    # Validate the final shape, including sources and publication fields.
    validate_dossier(data)

    english_html = render_report(data, "en")
    native_html = render_report(data, "native")

    # Preserve the old report before replacing the current report.
    manifest = archive_previous_report(old_data)

    # Write all generated files only after report validation succeeds.
    atomic_write_text(INDEX_EN, english_html)
    atomic_write_text(INDEX_NATIVE, native_html)
    write_json(LATEST_JSON, data)
    write_json(MANIFEST_FILE, manifest)
    atomic_write_text(ARCHIVE_HTML, render_archive(manifest))

    log("Report generated successfully.")
    log(f"English report: {INDEX_EN}")
    log(f"Native report: {INDEX_NATIVE}")
    log(f"Archive page: {ARCHIVE_HTML}")
    log(f"Latest JSON: {LATEST_JSON}")
    log(f"Verified sources: {len(data.get('sources', []))}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        log("Execution interrupted.")
        sys.exit(130)
    except Exception as exc:
        log(f"FATAL: {exc}")
        sys.exit(1)
