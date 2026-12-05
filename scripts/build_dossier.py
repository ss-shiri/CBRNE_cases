from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import sys
import shutil
from pathlib import Path
from urllib.parse import urlparse
import os
import json
import re
import time
import urllib.request
import urllib.error
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent

ARCHIVE = ROOT / "archive"
MANIFEST = ARCHIVE / "manifest.json"

INDEX_EN = ROOT / "index.html"
INDEX_NATIVE = ROOT / "index-native.html"
ARCHIVE_HTML = ROOT / "archive.html"
LATEST_JSON = ROOT / "latest.json"

SITE_URL = os.getenv(
    "SITE_URL",
    "https://ss-shiri.github.io/CBRNE_cases"
).rstrip("/")

MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.8-flash"
)

RTL_LANGUAGES = {
    "fa", "ar", "he", "ur", "ps", "dv"
}

DOMAINS = {
    "Chemical",
    "Biological",
    "Radiological",
    "Nuclear",
    "Explosive"
}

SEVERITIES = {
    "Low", "Moderate", "High", "Critical"
}


def log(message):
    print(f"[CBRNE] {message}", flush=True)


def utc_now():
    return dt.datetime.now(dt.timezone.utc)


def get_week_stamp(now):

    year, week, _ = now.isocalendar()

    case_id = f"CASE-{year}-W{week:02d}"

    start = now - dt.timedelta(days=7)

    date_range = (
        f"{start:%Y-%m-%d} to {now:%Y-%m-%d}"
    )

    return case_id, date_range


def read_json(path, default):

    if not path.exists():
        return default

    try:
        return json.loads(
            path.read_text(encoding="utf-8")
        )

    except (ValueError, OSError):
        return default


def write_json(path, data):

    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    path.write_text(
        json.dumps(
            data,
            indent=2,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )


def extract_json(text):

    text = text.strip()

    text = re.sub(
        r"^```(?:json)?\s*",
        "",
        text,
        flags=re.I
    )

    text = re.sub(
        r"\s*```$",
        "",
        text
    )

    try:
        return json.loads(text)

    except json.JSONDecodeError:

        match = re.search(
            r"\{.*\}",
            text,
            re.S
        )

        if not match:
            raise RuntimeError(
                "Gemini did not return valid JSON."
            )

        return json.loads(match.group())


def get_grounded_sources(response):

    sources = []

    candidates = getattr(
        response,
        "candidates",
        None
    ) or []

    for candidate in candidates:

        metadata = getattr(
            candidate,
            "grounding_metadata",
            None
        )

        if not metadata:
            continue

        chunks = getattr(
            metadata,
            "grounding_chunks",
            None
        ) or []

        for chunk in chunks:

            web = getattr(
                chunk,
                "web",
                None
            )

            if not web:
                continue

            url = getattr(web, "uri", "")

            title = getattr(
                web,
                "title",
                "Verified search result"
            )

            if not url:
                continue

            parsed = urlparse(url)

            if parsed.scheme != "https":
                continue

            if not parsed.netloc:
                continue

            if any(
                source["url"] == url
                for source in sources
            ):
                continue

            sources.append({
                "title": title,
                "url": url,
                "publisher": parsed.netloc,
                "language_label": "Original"
            })

    return sources


def validate_payload(data, case_id, date_range):

    required = [
        "category",
        "severity",
        "confidence",
        "country",
        "region",
        "native_lang_code",
        "native_lang_label",
        "en",
        "native"
    ]

    for field in required:

        if field not in data:
            raise ValueError(
                f"Missing required field: {field}"
            )

    if data["category"] not in DOMAINS:
        raise ValueError("Invalid CBRNE category.")

    if data["severity"] not in SEVERITIES:
        raise ValueError("Invalid severity.")

    for language in ("en", "native"):

        report = data[language]

        for field in (
            "title",
            "executive_summary",
            "technical_analysis",
            "osint_findings",
            "timeline"
        ):

            if field not in report:
                raise ValueError(
                    f"Missing {language}.{field}"
                )

        if not isinstance(
            report["osint_findings"],
            list
        ):
            raise ValueError(
                "Invalid OSINT findings."
            )

        if not isinstance(
            report["timeline"],
            list
        ):
            raise ValueError(
                "Invalid timeline."
            )

    data["case_id"] = case_id
    data["date_range"] = date_range

    return data


def generate_payload(case_id, date_range):

    api_key = os.getenv(
        "GEMINI_API_KEY",
        ""
    ).strip()

    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is missing."
        )

    client = genai.Client(
        api_key=api_key
    )

    prompt = f"""
You are an evidence-focused CBRNE public safety OSINT analyst.

Reporting period: {date_range}
Case ID: {case_id}

Research current public information using Google Search grounding.

Focus exclusively on:
- Publicly reported CBRNE incidents.
- Environmental and public-health alerts.
- Regulatory and institutional developments.
- Emergency response and safety measures.
- Nuclear and radiological safety monitoring.
- Chemical and biological safety governance.
- Explosive incident reporting at a non-operational level.

Never provide:
- Weapon construction or synthesis instructions.
- Hazardous material recipes or quantities.
- Operational attack methods.
- Tactical deployment or evasion instructions.
- Technical details that facilitate harmful activity.

Select one significant, well-documented development.

If no sufficiently documented event exists, report that honestly.
Never invent incidents, quotations, dates, statistics or sources.

Return ONLY a valid JSON object.

Required structure:

{{
  "category": "Chemical",
  "severity": "Low",
  "confidence": "High",
  "country": "Country",
  "region": "Region",
  "native_lang_code": "en",
  "native_lang_label": "EN",
  "en": {{
    "title": "Report title",
    "executive_summary": "Summary",
    "technical_analysis": "Safety-focused analysis",
    "osint_findings": ["Finding 1", "Finding 2"],
    "timeline": [
      {{
        "date": "YYYY-MM-DD",
        "event": "Documented event"
      }}
    ]
  }},
  "native": {{
    "title": "Localized title",
    "executive_summary": "Localized summary",
    "technical_analysis": "Localized analysis",
    "osint_findings": ["Finding 1"],
    "timeline": [
      {{
        "date": "YYYY-MM-DD",
        "event": "Localized event"
      }}
    ],
    "ui_labels": {{
      "executive_summary": "Localized label",
      "technical_analysis": "Localized label",
      "osint_findings": "Localized label",
      "timeline": "Localized label",
      "sources_and_docs": "Localized label"
    }}
  }}
}}

Use the primary reporting language of the jurisdiction
for the native report.

All factual claims must be supported by search results.
Use concise, neutral and objective language.
"""


    log(f"Using Gemini model: {MODEL}")

    response = client.models.generate_content(
        model=MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            tools=[
                types.Tool(
                    google_search=types.GoogleSearch()
                )
            ],
            temperature=0.2
        )
    )

    if not response.text:
        raise RuntimeError(
            "Gemini returned an empty response."
        )

    data = extract_json(response.text)

    sources = get_grounded_sources(response)

    if not sources:
        raise RuntimeError(
            "No Google Search grounding sources returned. "
            "Refusing to publish an unverified report."
        )

    data["sources"] = sources

    return validate_payload(
        data,
        case_id,
        date_range
    )


def archive_previous_issue():

    old = read_json(
        LATEST_JSON,
        {}
    )

    old_case = old.get("case_id")

    if not old_case:
        return

    ARCHIVE.mkdir(
        parents=True,
        exist_ok=True
    )

    for source, suffix in (
        (INDEX_EN, "en"),
        (INDEX_NATIVE, "native")
    ):

        if source.exists():

            target = ARCHIVE / (
                f"{old_case.lower()}-{suffix}.html"
            )

            if not target.exists():
                shutil.copy2(
                    source,
                    target
                )

    manifest = read_json(
        MANIFEST,
        []
    )

    if not any(
        item.get("case_id") == old_case
        for item in manifest
    ):

        manifest.insert(
            0,
            {
                "case_id": old_case,
                "date_range": old.get(
                    "date_range",
                    ""
                ),
                "category": old.get(
                    "category",
                    "CBRNE"
                ),
                "country": old.get(
                    "country",
                    ""
                ),
                "title_en": old.get(
                    "en",
                    {}
                ).get(
                    "title",
                    ""
                ),
                "en_file": (
                    f"{old_case.lower()}-en.html"
                ),
                "native_file": (
                    f"{old_case.lower()}-native.html"
                )
            }
        )

    write_json(
        MANIFEST,
        manifest
    )


def render_report(data, language):

    native = language == "native"

    report = data[language]

    lang = (
        data["native_lang_code"]
        if native
        else "en"
    )

    direction = (
        "rtl"
        if lang in RTL_LANGUAGES
        else "ltr"
    )

    labels = {
        "executive_summary": "Executive Summary",
        "technical_analysis": "Technical & Safety Assessment",
        "osint_findings": "Key OSINT Findings",
        "timeline": "Chronology",
        "sources_and_docs": "Verified Sources"
    }

    if native:
        labels.update(
            report.get("ui_labels", {})
        )

    def esc(value):
        return html.escape(
            str(value or "")
        )

    findings = "".join(
        f"<li>{esc(item)}</li>"
        for item in report["osint_findings"]
    )

    timeline = "".join(
        "<li>"
        f"<strong>{esc(item.get('date'))}</strong>"
        f" — {esc(item.get('event'))}"
        "</li>"
        for item in report["timeline"]
    )

    sources = "".join(
        (
            '<li><a href="'
            + esc(source["url"])
            + '" target="_blank" rel="noopener">'
            + esc(source["title"])
            + "</a> — "
            + esc(source["publisher"])
            + "</li>"
        )
        for source in data["sources"]
    )

    language_link = (
        "index.html"
        if native
        else "index-native.html"
    )

    return f"""<!DOCTYPE html>
<html lang="{esc(lang)}" dir="{direction}">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="{esc(report['executive_summary'][:150])}">
<title>{esc(data['case_id'])} — {esc(report['title'])}</title>
<style>
:root {{
--bg:#f4f3ef;
--paper:#fffefa;
--ink:#20201e;
--muted:#696963;
--accent:#a52a2a;
--line:#dedbd2;
}}
*{{box-sizing:border-box}}
body{{
margin:0;
background:var(--bg);
color:var(--ink);
font-family:Arial,sans-serif;
line-height:1.8;
}}
main{{
max-width:850px;
margin:auto;
padding:28px 20px 60px;
}}
header,section{{
background:var(--paper);
border:1px solid var(--line);
padding:22px;
margin-bottom:20px;
border-radius:8px;
}}
header{{border-top:4px solid var(--accent)}}
h1{{line-height:1.4}}
h2{{
font-size:1.15rem;
border-bottom:1px solid var(--line);
padding-bottom:8px;
}}
.meta{{
color:var(--muted);
font-size:.9rem;
}}
a{{color:var(--accent);overflow-wrap:anywhere}}
nav{{margin-bottom:20px}}
nav a{{margin-inline-end:15px}}
footer{{
color:var(--muted);
font-size:.8rem;
text-align:center;
}}
</style>
</head>
<body>
<main>
<nav>
<a href="index.html">English</a>
<a href="index-native.html">Native</a>
<a href="archive.html">Archive</a>
</nav>

<header>
<div class="meta">CBRNE WEEKLY OSINT DOSSIER</div>
<h1>{esc(report['title'])}</h1>
<p class="meta">
{esc(data['case_id'])} |
{esc(data['date_range'])}
</p>
<p>
<strong>{esc(data['category'])}</strong> |
<strong>{esc(data['severity'])}</strong> |
{esc(data['country'])} — {esc(data['region'])}
</p>
</header>

<section>
<h2>{esc(labels['executive_summary'])}</h2>
<p>{esc(report['executive_summary'])}</p>
</section>

<section>
<h2>{esc(labels['technical_analysis'])}</h2>
<p>{esc(report['technical_analysis'])}</p>
</section>

<section>
<h2>{esc(labels['osint_findings'])}</h2>
<ul>{findings}</ul>
</section>

<section>
<h2>{esc(labels['timeline'])}</h2>
<ul>{timeline}</ul>
</section>

<section>
<h2>{esc(labels['sources_and_docs'])}</h2>
<ol>{sources}</ol>
</section>

<footer>
CBRNE Public Safety & OSINT Monitoring.
<br>
Analytical awareness only.
</footer>
</main>
</body>
</html>"""


def render_archive(manifest):

    items = []

    for entry in manifest:

        title = html.escape(
            str(entry.get("title_en", "Untitled"))
        )

        case = html.escape(
            str(entry.get("case_id", ""))
        )

        filename = html.escape(
            str(entry.get("en_file", ""))
        )

        items.append(
            f'<li><a href="archive/{filename}">'
            f'{case} — {title}</a></li>'
        )

    content = "".join(items) or (
        "<li>No archived reports yet.</li>"
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>CBRNE Weekly Archive</title>
<style>
body{{font-family:Arial;max-width:850px;margin:40px auto;padding:20px;line-height:1.8}}
a{{color:#a52a2a}}
</style>
</head>
<body>
<h1>CBRNE Weekly Archive</h1>
<p><a href="index.html">Current report</a></p>
<ol>{content}</ol>
</body>
</html>"""


def main():
    ARCHIVE.mkdir(parents=True, exist_ok=True)

    if not MANIFEST.exists():
        write_json(MANIFEST, [])
    now = utc_now()

    case_id, date_range = get_week_stamp(now)

    log(f"Starting {case_id}")

    old = read_json(
        LATEST_JSON,
        {}
    )

    if old.get("case_id") == case_id:
        log("This weekly case already exists.")

        if (
            INDEX_EN.exists()
            and INDEX_NATIVE.exists()
        ):
            log("Keeping existing report.")
            return

    payload = generate_payload(
        case_id,
        date_range
    )

    archive_previous_issue()

    INDEX_EN.write_text(
        render_report(payload, "en"),
        encoding="utf-8"
    )

    INDEX_NATIVE.write_text(
        render_report(payload, "native"),
        encoding="utf-8"
    )

    write_json(
        LATEST_JSON,
        payload
    )

    manifest = read_json(
        MANIFEST,
        []
    )

    ARCHIVE_HTML.write_text(
        render_archive(manifest),
        encoding="utf-8"
    )

    log("Report generated successfully.")
    log(f"English: {INDEX_EN}")
    log(f"Native: {INDEX_NATIVE}")
    log(f"JSON: {LATEST_JSON}")


if __name__ == "__main__":

    try:
        main()

    except Exception as exc:

        log(f"FATAL: {exc}")

        sys.exit(1)
