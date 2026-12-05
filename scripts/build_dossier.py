from __future__ import annotations

import datetime as dt
import html
import os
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

SITE_URL = os.getenv(
    "SITE_URL",
    "https://ss-shiri.github.io/CBRNE_cases"
).strip().rstrip("/")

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


def esc(value) -> str:
    return html.escape(str(value or ""), quote=True)


def atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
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
            temporary_path = Path(temporary_file.name)
            temporary_file.write(content)
            temporary_file.flush()
            os.fsync(temporary_file.fileno())

        temporary_path.replace(path)

    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def safe_https_url(value) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None

    url = value.strip()

    try:
        parsed = urlparse(url)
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


def get_label(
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
        raise ValueError(f"Unsupported language: {language}")

    report = data.get(language)
    if not isinstance(report, dict):
        raise ValueError(f"Missing or invalid {language} report")

    native = language == "native"
    lang_code = (
        str(data.get("native_lang_code", "en")).lower()
        if native
        else "en"
    )
    direction = "rtl" if lang_code in RTL_LANGUAGES else "ltr"

    headings = {
        "domain": get_label(report, "domain", "Domain", native),
        "severity": get_label(report, "severity", "Severity", native),
        "confidence": get_label(report, "confidence", "Confidence", native),
        "location": get_label(report, "location", "Location", native),
        "summary": get_label(
            report,
            "executive_summary",
            "Executive Summary",
            native,
        ),
        "analysis": get_label(
            report,
            "technical_analysis",
            "Technical & Safety Assessment",
            native,
        ),
        "findings": get_label(
            report,
            "osint_findings",
            "Key OSINT Findings",
            native,
        ),
        "timeline": get_label(report, "timeline", "Chronology", native),
        "sources": get_label(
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
        f"<li>{esc(item)}</li>"
        for item in findings
        if isinstance(item, str) and item.strip()
    )

    timeline = report.get("timeline", [])
    if not isinstance(timeline, list):
        timeline = []

    timeline_html = []
    for item in timeline:
        if not isinstance(item, dict):
            continue

        event_date = esc(item.get("date", ""))
        event = esc(item.get("event", ""))

        if event_date or event:
            timeline_html.append(
                f"<li><strong>{event_date}</strong> — {event}</li>"
            )

    sources = data.get("sources", [])
    if not isinstance(sources, list):
        sources = []

    source_html = []
    for source in sources:
        if not isinstance(source, dict):
            continue

        url = safe_https_url(source.get("url"))
        if not url:
            continue

        title = esc(source.get("title", "Source"))
        publisher = esc(source.get("publisher", ""))
        publisher_text = f" — {publisher}" if publisher else ""

        source_html.append(
            f'<li><a href="{esc(url)}" target="_blank" '
            f'rel="noopener noreferrer">{title}</a>{publisher_text}</li>'
        )

    site_url = safe_https_url(SITE_URL)
    if not site_url:
        raise ValueError("SITE_URL must be a valid HTTPS URL")

    title = esc(report.get("title", "Untitled report"))
    summary = esc(report.get("executive_summary", ""))
    analysis = esc(report.get("technical_analysis", ""))

    return f"""<!DOCTYPE html>
<html lang="{esc(lang_code)}" dir="{direction}">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="index,follow">
  <meta name="description" content="{summary[:300]}">
  <title>{esc(data.get("case_id"))} — {title}</title>
  <link rel="stylesheet" href="{esc(site_url)}/assets/css/style.css">
</head>
<body>
  <div class="container">
    <header>
      <div class="brand">CBRNE INTELLIGENCE</div>
      <nav>
        <a href="{esc(site_url)}/index.html">English</a>
        <a href="{esc(site_url)}/index-native.html">Native</a>
        <a href="{esc(site_url)}/archive.html">Archive</a>
      </nav>
    </header>

    <main>
      <section class="hero">
        <div class="badge">WEEKLY OSINT DOSSIER</div>
        <h1>{title}</h1>
        <p class="case">{esc(data.get("case_id"))}</p>
        <p>{esc(data.get("date_range"))}</p>
      </section>

      <section class="metadata">
        <div>
          <label>{esc(headings["domain"])}</label>
          <strong>{esc(data.get("category"))}</strong>
        </div>
        <div>
          <label>{esc(headings["severity"])}</label>
          <strong class="severity">{esc(data.get("severity"))}</strong>
        </div>
        <div>
          <label>{esc(headings["confidence"])}</label>
          <strong>{esc(data.get("confidence"))}</strong>
        </div>
        <div>
          <label>{esc(headings["location"])}</label>
          <strong>{esc(data.get("country"))} — {esc(data.get("region"))}</strong>
        </div>
      </section>

      <section class="content">
        <h2>{esc(headings["summary"])}</h2>
        <p>{summary}</p>

        <h2>{esc(headings["analysis"])}</h2>
        <p>{analysis}</p>

        <h2>{esc(headings["findings"])}</h2>
        <ul>{findings_html}</ul>

        <h2>{esc(headings["timeline"])}</h2>
        <div class="timeline">
          <ul>{"".join(timeline_html)}</ul>
        </div>

        <h2>{esc(headings["sources"])}</h2>
        <ol class="sources">{"".join(source_html)}</ol>
      </section>
    </main>

    <footer>
      <p>CBRNE Intelligence — Public Safety &amp; OSINT Monitoring</p>
      <p>Generated: {esc(data.get("generated_at", ""))}</p>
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

        expected_en = f"{case_id.lower()}-en.html"
        expected_native = f"{case_id.lower()}-native.html"

        en_file = str(entry.get("en_file", ""))
        native_file = str(entry.get("native_file", ""))

        if en_file != expected_en or native_file != expected_native:
            continue

        title = esc(entry.get("title_en", "Untitled report"))
        country = esc(entry.get("country", ""))
        category = esc(entry.get("category", ""))
        date_range = esc(entry.get("date_range", ""))

        location = country
        if category:
            location += f" — {category}" if location else category

        entries_html.append(
            f"""
      <article class="archive-item">
        <h2>{esc(case_id)}</h2>
        <h3>{title}</h3>
        <p>{location}</p>
        <p>{date_range}</p>
        <a href="archive/{esc(en_file)}">English report</a>
        |
        <a href="archive/{esc(native_file)}">Native report</a>
      </article>
"""
        )

    entries = (
        "\n".join(entries_html)
        if entries_html
        else "<p>No archived reports available.</p>"
    )

    site_url = safe_https_url(SITE_URL)
    if not site_url:
        raise ValueError("SITE_URL must be a valid HTTPS URL")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="index,follow">
  <title>CBRNE Intelligence — Archive</title>
  <link rel="stylesheet" href="{esc(site_url)}/assets/css/style.css">
</head>
<body>
  <div class="container">
    <header>
      <div class="brand">CBRNE INTELLIGENCE</div>
      <nav>
        <a href="{esc(site_url)}/index.html">Current report</a>
        <a href="{esc(site_url)}/archive.html">Archive</a>
        <a href="{esc(site_url)}/index-native.html">Native</a>
      </nav>
    </header>

    <main>
      <section class="hero">
        <div class="badge">REPORT REPOSITORY</div>
        <h1>Weekly OSINT Archive</h1>
        <p>Historical CBRNE public-safety dossiers.</p>
      </section>

      <section class="content">
        {entries}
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
    if (
        not isinstance(old_case_id, str)
        or not re.fullmatch(r"CASE-\d{4}-W\d{2}", old_case_id)
    ):
        return manifest

    if any(
        isinstance(entry, dict)
        and entry.get("case_id") == old_case_id
        for entry in manifest
    ):
        return manifest

    if not INDEX_EN.is_file() or not INDEX_NATIVE.is_file():
        log("Previous report pages are absent; skipping archive copy.")
        return manifest

    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)

    en_name = f"{old_case_id.lower()}-en.html"
    native_name = f"{old_case_id.lower()}-native.html"

    shutil.copy2(INDEX_EN, ARCHIVE_DIR / en_name)
    shutil.copy2(INDEX_NATIVE, ARCHIVE_DIR / native_name)

    old_en = old_data.get("en", {})
    title_en = (
        old_en.get("title", "Untitled report")
        if isinstance(old_en, dict)
        else "Untitled report"
    )

    manifest.insert(
        0,
        {
            "case_id": old_case_id,
            "date_range": old_data.get("date_range", ""),
            "category": old_data.get("category", "CBRNE"),
            "country": old_data.get("country", ""),
            "title_en": title_en,
            "en_file": en_name,
            "native_file": native_name,
        },
    )

    return manifest


def main() -> None:
    if not os.getenv("OPENROUTER_API_KEY", "").strip():
        raise RuntimeError(
            "OPENROUTER_API_KEY is missing. "
            "Add it under repository Actions secrets."
        )

    if not safe_https_url(SITE_URL):
        raise RuntimeError("SITE_URL must be a valid HTTPS URL.")

    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)

    if not MANIFEST_FILE.exists():
        write_json(MANIFEST_FILE, [])

    case_id, date_range = weekly_identity()
    log(f"Starting {case_id}")

    old_data = read_json(LATEST_JSON, {})
    if not isinstance(old_data, dict):
        old_data = {}

    if (
        old_data.get("case_id") == case_id
        and INDEX_EN.is_file()
        and INDEX_NATIVE.is_file()
        and ARCHIVE_HTML.is_file()
    ):
        log("This week's dossier already exists; keeping it.")
        return

    log("Generating dossier with OpenRouter.")
    data = generate_report(case_id, date_range)

    if not isinstance(data, dict):
        raise RuntimeError("Report generator returned an invalid object.")

    data["case_id"] = case_id
    data["date_range"] = date_range
    data["generated_at"] = (
        dt.datetime.now(dt.timezone.utc)
        .replace(microsecond=0)
        .isoformat()
    )

    validate_dossier(data)

    # Render before modifying the currently published files.
    english_html = render_report(data, "en")
    native_html = render_report(data, "native")

    manifest = archive_previous_report(old_data)

    atomic_write_text(INDEX_EN, english_html)
    atomic_write_text(INDEX_NATIVE, native_html)
    write_json(LATEST_JSON, data)
    write_json(MANIFEST_FILE, manifest)
    atomic_write_text(ARCHIVE_HTML, render_archive(manifest))

    log("Dossier generated successfully.")
    log(f"English report: {INDEX_EN}")
    log(f"Native report: {INDEX_NATIVE}")
    log(f"Archive page: {ARCHIVE_HTML}")
    log(f"Latest JSON: {LATEST_JSON}")
    log(f"Sources: {len(data.get('sources', []))}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        log("Execution interrupted.")
        sys.exit(130)
    except Exception as exc:
        log(f"FATAL: {exc}")
        sys.exit(1)
