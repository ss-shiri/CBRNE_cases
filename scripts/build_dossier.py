from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import sys
import shutil
import time
import urllib.request
import urllib.error

from pathlib import Path
from urllib.parse import urlparse


# ============================================================
# CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parent.parent

ARCHIVE = ROOT / "archive"
MANIFEST = ARCHIVE / "manifest.json"

INDEX_EN = ROOT / "index.html"
INDEX_NATIVE = ROOT / "index-native.html"
ARCHIVE_HTML = ROOT / "archive.html"
LATEST_JSON = ROOT / "latest.json"

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

OPENROUTER_API_KEY = os.getenv(
    "OPENROUTER_API_KEY", ""
).strip()

OPENROUTER_MODEL = os.getenv(
    "OPENROUTER_MODEL",
    "openrouter/free"
).strip()

SITE_URL = os.getenv(
    "SITE_URL",
    "https://ss-shiri.github.io/CBRNE_cases/"
).rstrip("/")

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

MAX_RETRIES = 4
REQUEST_TIMEOUT = 180


# ============================================================
# LOGGING
# ============================================================

def log(message):
    print(f"[CBRNE] {message}", flush=True)


# ============================================================
# DATE MANAGEMENT
# ============================================================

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


# ============================================================
# JSON FILE MANAGEMENT
# ============================================================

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


# ============================================================
# JSON RESPONSE PARSER
# ============================================================

def extract_json(text):

    if isinstance(text, list):

        text = "".join(
            item.get("text", "")
            for item in text
            if isinstance(item, dict)
        )

    if not isinstance(text, str) or not text.strip():
        raise RuntimeError(
            "OpenRouter returned an empty response."
        )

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
                "OpenRouter did not return valid JSON."
            )

        return json.loads(match.group())


# ============================================================
# OPENROUTER WEB CITATIONS
# ============================================================

def get_grounded_sources(message):

    sources = []
    annotations = message.get("annotations", []) or []

    for annotation in annotations:

        if not isinstance(annotation, dict):
            continue

        citation = annotation.get(
            "url_citation",
            {}
        )

        if not isinstance(citation, dict):
            continue

        url = citation.get("url", "").strip()

        title = citation.get(
            "title",
            "Verified search result"
        ).strip()

        if not url:
            continue

        parsed = urlparse(url)

        if parsed.scheme != "https":
            continue

        if not parsed.netloc:
            continue

        if any(
            item["url"] == url
            for item in sources
        ):
            continue

        sources.append({
            "title": title,
            "url": url,
            "publisher": parsed.netloc,
            "language_label": "Original"
        })

    return sources


# ============================================================
# OPENROUTER HTTP REQUEST
# ============================================================

def openrouter_request(payload):

    if not OPENROUTER_API_KEY:
        raise RuntimeError(
            "OPENROUTER_API_KEY is missing. "
            "Add it to GitHub Repository Secrets."
        )

    body = json.dumps(payload).encode("utf-8")

    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": SITE_URL,
        "X-Title": "CBRNE Weekly OSINT Dossier"
    }

    request = urllib.request.Request(
        OPENROUTER_URL,
        data=body,
        headers=headers,
        method="POST"
    )

    for attempt in range(1, MAX_RETRIES + 1):

        try:

            log(
                f"OpenRouter request "
                f"(attempt {attempt}/{MAX_RETRIES})"
            )

            with urllib.request.urlopen(
                request,
                timeout=REQUEST_TIMEOUT
            ) as response:

                raw = response.read().decode("utf-8")

                return json.loads(raw)

        except urllib.error.HTTPError as exc:

            error_body = exc.read().decode(
                "utf-8",
                errors="replace"
            )

            log(
                f"OpenRouter HTTP error: {exc.code}"
            )

            if exc.code in (408, 425, 429, 500, 502, 503, 504):

                if attempt < MAX_RETRIES:

                    delay = min(
                        15 * (2 ** (attempt - 1)),
                        120
                    )

                    log(
                        f"Temporary API failure. "
                        f"Retrying in {delay} seconds."
                    )

                    time.sleep(delay)
                    continue

            raise RuntimeError(
                f"OpenRouter API error {exc.code}: "
                f"{error_body[:1500]}"
            ) from exc

        except urllib.error.URLError as exc:

            if attempt < MAX_RETRIES:

                delay = min(
                    10 * attempt,
                    60
                )

                log(
                    f"Network error. "
                    f"Retrying in {delay} seconds."
                )

                time.sleep(delay)
                continue

            raise RuntimeError(
                f"OpenRouter connection failed: {exc}"
            ) from exc

        except TimeoutError as exc:

            if attempt < MAX_RETRIES:
                time.sleep(15 * attempt)
                continue

            raise RuntimeError(
                "OpenRouter request timed out."
            ) from exc

    raise RuntimeError(
        "OpenRouter request failed after all retries."
    )


# ============================================================
# PAYLOAD VALIDATION
# ============================================================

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
        raise ValueError(
            "Invalid CBRNE category."
        )

    if data["severity"] not in SEVERITIES:
        raise ValueError(
            "Invalid severity."
        )

    if data["confidence"] not in {
        "Low", "Moderate", "High"
    }:
        raise ValueError(
            "Invalid confidence level."
        )

    for language in ("en", "native"):

        report = data[language]

        if not isinstance(report, dict):
            raise ValueError(
                f"Invalid {language} report."
            )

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

        for item in report["timeline"]:

            if not isinstance(item, dict):
                raise ValueError(
                    "Invalid timeline item."
                )

            if not item.get("date") or not item.get("event"):
                raise ValueError(
                    "Incomplete timeline item."
                )

    native_code = str(
        data["native_lang_code"]
    ).lower().strip()

    if not re.fullmatch(r"[a-z]{2,3}", native_code):
        raise ValueError(
            "Invalid native language code."
        )

    data["native_lang_code"] = native_code
    data["case_id"] = case_id
    data["date_range"] = date_range

    return data


# ============================================================
# GENERATE CBRNE DOSSIER USING OPENROUTER
# ============================================================

def generate_payload(case_id, date_range):

    if not OPENROUTER_API_KEY:
        raise RuntimeError(
            "OPENROUTER_API_KEY is missing."
        )

    log(
        f"Using OpenRouter model: {OPENROUTER_MODEL}"
    )

    prompt = f"""
You are an evidence-focused CBRNE public safety OSINT analyst.

REPORTING PERIOD:
{date_range}

CASE ID:
{case_id}

RESEARCH REQUIREMENTS:

Research recent publicly documented developments
within the reporting period.

Focus exclusively on:

- Publicly reported CBRNE incidents.
- Environmental and public-health alerts.
- Regulatory and institutional developments.
- Emergency response and safety measures.
- Nuclear and radiological safety monitoring.
- Chemical and biological safety governance.
- Explosive incident reporting at a non-operational level.

SAFETY RESTRICTIONS:

Never provide:

- Weapon construction instructions.
- Chemical or biological synthesis procedures.
- Hazardous material recipes or quantities.
- Operational attack methods.
- Tactical deployment or evasion instructions.
- Technical details that facilitate harmful activity.

SELECT ONE SIGNIFICANT DEVELOPMENT.

If no sufficiently documented event exists,
state this honestly.

Never invent:

- Incidents.
- Quotations.
- Dates.
- Statistics.
- Sources.
- Official statements.

LANGUAGE REQUIREMENTS:

Produce two complete reports:

1. English.
2. The primary reporting language of the
   jurisdiction involved.

The native report must contain localized UI labels.

SOURCE REQUIREMENTS:

Use web search to research the event.

Cite factual claims with verifiable sources.

Return ONLY valid JSON.

REQUIRED JSON STRUCTURE:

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
    "osint_findings": [
      "Finding 1",
      "Finding 2"
    ],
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
    "osint_findings": [
      "Localized finding"
    ],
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

Use concise, neutral and objective language.

The report must distinguish confirmed facts
from preliminary or unverified reporting.

Do not present speculation as established fact.
"""

    payload = {
        "model": OPENROUTER_MODEL,

        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a professional public-safety "
                    "OSINT analyst. Follow the requested "
                    "JSON structure and safety restrictions."
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ],

        "temperature": 0.2,

        "max_tokens": 12000,

        "response_format": {
            "type": "json_object"
        },

        "tools": [
            {
                "type": "openrouter:web_search",
                "parameters": {
                    "engine": "exa",
                    "max_results": 8,
                    "max_total_results": 20,
                    "search_context_size": "high",
                    "max_uses": 5
                }
            }
        ]
    }

    response = openrouter_request(payload)

    choices = response.get("choices", [])

    if not choices:
        raise RuntimeError(
            "OpenRouter returned no choices."
        )

    message = choices[0].get("message", {})

    content = message.get("content")

    if not content:
        raise RuntimeError(
            "OpenRouter returned empty content."
        )

    data = extract_json(content)

    sources = get_grounded_sources(message)

    if not sources:

        raise RuntimeError(
            "No verified web-search citations were returned. "
            "Refusing to publish an unverified report."
        )

    data["sources"] = sources

    log(
        f"Verified web citations: {len(sources)}"
    )

    return validate_payload(
        data,
        case_id,
        date_range
    )


# ============================================================
# ARCHIVE PREVIOUS ISSUE
# ============================================================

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

    if not isinstance(manifest, list):
        manifest = []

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


# ============================================================
# HTML REPORT RENDERER
# ============================================================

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
            + '" target="_blank" rel="noopener noreferrer">'
            + esc(source["title"])
            + "</a> — "
            + esc(source["publisher"])
            + "</li>"
        )
        for source in data["sources"]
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

* {{
box-sizing:border-box;
}}

body {{
margin:0;
background:var(--bg);
color:var(--ink);
font-family:Arial,sans-serif;
line-height:1.8;
}}

main {{
max-width:850px;
margin:auto;
padding:28px 20px 60px;
}}

header,section {{
background:var(--paper);
border:1px solid var(--line);
padding:22px;
margin-bottom:20px;
border-radius:8px;
}}

header {{
border-top:4px solid var(--accent);
}}

h1 {{
line-height:1.4;
}}

h2 {{
font-size:1.15rem;
border-bottom:1px solid var(--line);
padding-bottom:8px;
}}

.meta {{
color:var(--muted);
font-size:.9rem;
}}

a {{
color:var(--accent);
overflow-wrap:anywhere;
}}

nav {{
margin-bottom:20px;
}}

nav a {{
margin-inline-end:15px;
}}

footer {{
color:var(--muted);
font-size:.8rem;
text-align:center;
}}

li {{
margin-bottom:8px;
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

<div class="meta">
CBRNE WEEKLY OSINT DOSSIER
</div>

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

<p class="meta">
OSINT Confidence: {esc(data['confidence'])}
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


# ============================================================
# ARCHIVE PAGE
# ============================================================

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
body {{
font-family:Arial,sans-serif;
max-width:850px;
margin:40px auto;
padding:20px;
line-height:1.8;
}}

a {{
color:#a52a2a;
}}

li {{
margin-bottom:12px;
}}
</style>

</head>

<body>

<h1>CBRNE Weekly Archive</h1>

<p><a href="index.html">Current report</a></p>

<ol>{content}</ol>

</body>
</html>"""


# ============================================================
# MAIN
# ============================================================

def main():

    log("Starting CBRNE pipeline.")

    if not OPENROUTER_API_KEY:
        raise RuntimeError(
            "OPENROUTER_API_KEY is missing."
        )

    log(
        f"Provider: OpenRouter | Model: {OPENROUTER_MODEL}"
    )

    ARCHIVE.mkdir(
        parents=True,
        exist_ok=True
    )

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

        if (
            INDEX_EN.exists()
            and INDEX_NATIVE.exists()
        ):

            log(
                "This weekly dossier already exists. "
                "Keeping existing report."
            )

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
    log(f"Archive: {ARCHIVE_HTML}")
    log(f"JSON: {LATEST_JSON}")

    log("CBRNE pipeline completed successfully.")


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":

    try:
        main()

    except KeyboardInterrupt:

        log("Execution interrupted.")
        sys.exit(130)

    except Exception as exc:

        log(f"FATAL: {exc}")
        sys.exit(1)
