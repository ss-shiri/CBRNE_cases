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

OPENROUTER_URL = (
    "https://openrouter.ai/api/v1/chat/completions"
)

OPENROUTER_API_KEY = os.getenv(
    "OPENROUTER_API_KEY", ""
).strip()

OPENROUTER_MODEL = os.getenv(
    "OPENROUTER_MODEL", "openrouter/free"
).strip()

SITE_URL = os.getenv(
    "SITE_URL",
    "https://ss-shiri.github.io/CBRNE_cases/"
).strip().rstrip("/")

MAX_RETRIES = 4
REQUEST_TIMEOUT = 180
MAX_TOKENS = 12000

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

CONFIDENCE_LEVELS = {
    "Low", "Moderate", "High"
}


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

    temporary = path.with_suffix(
        path.suffix + ".tmp"
    )

    temporary.write_text(
        json.dumps(
            data,
            indent=2,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    temporary.replace(path)


def atomic_write(path, content):

    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary = path.with_suffix(
        path.suffix + ".tmp"
    )

    temporary.write_text(
        content,
        encoding="utf-8"
    )

    temporary.replace(path)


# ============================================================
# JSON RESPONSE PARSER
# ============================================================

def extract_json(content):

    if isinstance(content, list):

        parts = []

        for item in content:

            if isinstance(item, dict):
                if item.get("type") == "text":
                    parts.append(
                        item.get("text", "")
                    )

        content = "\n".join(parts)

    if not isinstance(content, str):
        raise RuntimeError(
            "OpenRouter returned an unsupported response format."
        )

    content = content.strip()

    if not content:
        raise RuntimeError(
            "OpenRouter returned empty content."
        )

    content = re.sub(
        r"^```(?:json)?\s*",
        "",
        content,
        flags=re.I
    )

    content = re.sub(
        r"\s*```$",
        "",
        content
    )

    try:
        result = json.loads(content)

    except json.JSONDecodeError:

        match = re.search(
            r"\{.*\}",
            content,
            re.S
        )

        if not match:
            raise RuntimeError(
                "OpenRouter did not return valid JSON."
            )

        try:
            result = json.loads(match.group())

        except json.JSONDecodeError as exc:
            raise RuntimeError(
                "OpenRouter returned malformed JSON."
            ) from exc

    if not isinstance(result, dict):
        raise RuntimeError(
            "The generated JSON must be an object."
        )

    return result


# ============================================================
# SOURCE VALIDATION
# ============================================================

def get_grounded_sources(message):

    sources = []

    annotations = message.get(
        "annotations", []
    ) or []

    for annotation in annotations:

        if not isinstance(annotation, dict):
            continue

        citation = annotation.get(
            "url_citation"
        )

        if not isinstance(citation, dict):
            continue

        url = str(
            citation.get("url", "")
        ).strip()

        title = str(
            citation.get(
                "title",
                "Web search result"
            )
        ).strip()

        if not url:
            continue

        try:
            parsed = urlparse(url)

        except ValueError:
            continue

        if parsed.scheme != "https":
            continue

        if not parsed.hostname:
            continue

        if parsed.username or parsed.password:
            continue

        if any(
            item["url"] == url
            for item in sources
        ):
            continue

        sources.append({
            "title": title[:300],
            "url": url,
            "publisher": parsed.hostname,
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
            "Configure it in GitHub Repository Secrets."
        )

    headers = {
        "Authorization": (
            f"Bearer {OPENROUTER_API_KEY}"
        ),
        "Content-Type": "application/json",
        "HTTP-Referer": SITE_URL,
        "X-Title": "CBRNE Weekly OSINT Dossier"
    }

    body = json.dumps(
        payload
    ).encode("utf-8")

    for attempt in range(
        1,
        MAX_RETRIES + 1
    ):

        request = urllib.request.Request(
            OPENROUTER_URL,
            data=body,
            headers=headers,
            method="POST"
        )

        try:

            log(
                f"OpenRouter request "
                f"({attempt}/{MAX_RETRIES})"
            )

            with urllib.request.urlopen(
                request,
                timeout=REQUEST_TIMEOUT
            ) as response:

                raw = response.read().decode(
                    "utf-8"
                )

                result = json.loads(raw)

                if not isinstance(result, dict):
                    raise RuntimeError(
                        "Invalid OpenRouter API response."
                    )

                if result.get("error"):
                    raise RuntimeError(
                        f"OpenRouter returned an error: "
                        f"{result['error']}"
                    )

                return result

        except urllib.error.HTTPError as exc:

            error_body = exc.read().decode(
                "utf-8",
                errors="replace"
            )

            retryable = {
                408, 425, 429,
                500, 502, 503, 504
            }

            if (
                exc.code in retryable
                and attempt < MAX_RETRIES
            ):

                retry_after = exc.headers.get(
                    "Retry-After"
                )

                try:
                    delay = int(retry_after)

                except (TypeError, ValueError):
                    delay = min(
                        10 * (2 ** (attempt - 1)),
                        120
                    )

                delay = max(
                    1,
                    min(delay, 120)
                )

                log(
                    f"HTTP {exc.code}. "
                    f"Retrying in {delay}s."
                )

                time.sleep(delay)
                continue

            raise RuntimeError(
                f"OpenRouter HTTP {exc.code}: "
                f"{error_body[:2000]}"
            ) from exc

        except urllib.error.URLError as exc:

            if attempt < MAX_RETRIES:

                delay = min(
                    10 * attempt,
                    60
                )

                log(
                    f"Network error. "
                    f"Retrying in {delay}s."
                )

                time.sleep(delay)
                continue

            raise RuntimeError(
                f"OpenRouter connection failed: {exc}"
            ) from exc

        except TimeoutError as exc:

            if attempt < MAX_RETRIES:

                delay = min(
                    15 * attempt,
                    60
                )

                log(
                    f"Request timed out. "
                    f"Retrying in {delay}s."
                )

                time.sleep(delay)
                continue

            raise RuntimeError(
                "OpenRouter request timed out."
            ) from exc

        except json.JSONDecodeError as exc:

            raise RuntimeError(
                "OpenRouter returned invalid HTTP JSON."
            ) from exc

    raise RuntimeError(
        "OpenRouter request failed after all retries."
    )


# ============================================================
# PAYLOAD VALIDATION
# ============================================================

def validate_payload(data, case_id, date_range):

    if not isinstance(data, dict):
        raise ValueError(
            "Invalid dossier payload."
        )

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

    if data["confidence"] not in CONFIDENCE_LEVELS:
        raise ValueError(
            "Invalid confidence level."
        )

    for field in (
        "country",
        "region",
        "native_lang_label"
    ):

        if not isinstance(data[field], str):
            raise ValueError(
                f"Invalid {field}."
            )

        if not data[field].strip():
            raise ValueError(
                f"Empty {field}."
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

        for field in (
            "title",
            "executive_summary",
            "technical_analysis"
        ):

            if not isinstance(report[field], str):
                raise ValueError(
                    f"Invalid {language}.{field}"
                )

            if not report[field].strip():
                raise ValueError(
                    f"Empty {language}.{field}"
                )

        findings = report["osint_findings"]

        if (
            not isinstance(findings, list)
            or not findings
            or not all(
                isinstance(item, str) and item.strip()
                for item in findings
            )
        ):
            raise ValueError(
                f"Invalid {language} OSINT findings."
            )

        timeline = report["timeline"]

        if not isinstance(timeline, list):
            raise ValueError(
                f"Invalid {language} timeline."
            )

        for item in timeline:

            if not isinstance(item, dict):
                raise ValueError(
                    "Invalid timeline item."
                )

            date = str(
                item.get("date", "")
            ).strip()

            event = str(
                item.get("event", "")
            ).strip()

            try:
                dt.date.fromisoformat(date)

            except ValueError as exc:
                raise ValueError(
                    f"Invalid timeline date: {date}"
                ) from exc

            if not event:
                raise ValueError(
                    "Timeline event cannot be empty."
                )

    native_code = str(
        data["native_lang_code"]
    ).lower().strip()

    if not re.fullmatch(
        r"[a-z]{2,3}",
        native_code
    ):
        raise ValueError(
            "Invalid native language code."
        )

    data["native_lang_code"] = native_code

    data["case_id"] = case_id
    data["date_range"] = date_range

    return data


# ============================================================
# GENERATE DOSSIER USING OPENROUTER
# ============================================================

def generate_payload(case_id, date_range):

    if not OPENROUTER_API_KEY:
        raise RuntimeError(
            "OPENROUTER_API_KEY is missing."
        )

    log(
        f"Provider: OpenRouter | Model: {OPENROUTER_MODEL}"
    )

    prompt = f"""
You are an evidence-focused CBRNE public safety
and public-information OSINT analyst.

REPORTING PERIOD:
{date_range}

CASE ID:
{case_id}

RESEARCH OBJECTIVE:

Identify one significant, publicly documented
development during the reporting period.

Permitted subjects:

- Publicly reported CBRNE incidents.
- Environmental and public-health alerts.
- Regulatory and institutional developments.
- Emergency response and public safety measures.
- Nuclear and radiological safety monitoring.
- Chemical and biological safety governance.
- Non-operational reporting on explosive incidents.

SAFETY RESTRICTIONS:

Keep all reporting at a public-safety,
institutional and non-operational level.

Do not provide:

- Construction or synthesis instructions.
- Recipes, quantities or procedures involving
  hazardous substances.
- Weaponization instructions.
- Attack planning or operational methods.
- Tactical deployment or evasion information.
- Details that facilitate harmful activities.

EVIDENCE REQUIREMENTS:

Use the OpenRouter web search tool.

Prioritize:
- Government agencies.
- International organizations.
- Scientific institutions.
- Established news organizations.
- Official emergency and regulatory authorities.

Do not invent:
- Events.
- Dates.
- Statistics.
- Quotations.
- Sources.
- Institutional statements.

Distinguish confirmed facts from preliminary reports.

If no sufficiently documented development exists,
report the absence of a verified event honestly.
Do not manufacture an incident to fill the report.

LANGUAGE:

Produce two complete reports:

1. English.
2. The primary reporting language of the
   jurisdiction involved.

For an international development without a single
jurisdiction, use Persian (fa) as the native language.

The native report must include localized UI labels.

JSON REQUIREMENTS:

Return ONLY one valid JSON object.

Use this exact structure:

{{
  "category": "Chemical",
  "severity": "Low",
  "confidence": "High",
  "country": "Country",
  "region": "Region",
  "native_lang_code": "fa",
  "native_lang_label": "فارسی",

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

Do not include Markdown fences.

Keep language concise, neutral and objective.

Never present speculation as established fact.
"""

    payload = {
        "model": OPENROUTER_MODEL,

        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a professional public-safety "
                    "OSINT analyst. Follow the exact JSON "
                    "structure and safety restrictions. "
                    "Use web search before making factual claims."
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ],

        "temperature": 0.2,

        "max_tokens": MAX_TOKENS,

        "response_format": {
            "type": "json_object"
        },

        "tools": [
            {
                "type": "openrouter:web_search"
            }
        ]
    }

    response = openrouter_request(payload)

    choices = response.get("choices", [])

    if not choices:
        raise RuntimeError(
            "OpenRouter returned no choices."
        )

    message = choices[0].get(
        "message", {}
    )

    if not isinstance(message, dict):
        raise RuntimeError(
            "Invalid OpenRouter message."
        )

    if choices[0].get("finish_reason") == "length":
        raise RuntimeError(
            "Response was truncated. Increase MAX_TOKENS "
            "or reduce report length."
        )

    content = message.get("content")

    data = extract_json(content)

    sources = get_grounded_sources(message)

    if not sources:

        raise RuntimeError(
            "No URL citations were returned in the "
            "OpenRouter response annotations. "
            "Refusing to publish an unverified dossier."
        )

    data["sources"] = sources

    log(
        f"Retrieved citations: {len(sources)}"
    )

    return validate_payload(
        data,
        case_id,
        date_range
    )


# ============================================================
# ARCHIVE MANAGEMENT
# ============================================================

def archive_previous_issue():

    old = read_json(
        LATEST_JSON,
        {}
    )

    if not isinstance(old, dict):
        return

    old_case = old.get("case_id")

    if not old_case:
        return

    if not re.fullmatch(
        r"CASE-\d{4}-W\d{2}",
        str(old_case)
    ):
        raise ValueError(
            "Invalid previous case ID."
        )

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
        isinstance(item, dict)
        and item.get("case_id") == old_case
        for item in manifest
    ):

        old_en = old.get("en", {})

        manifest.insert(
            0,
            {
                "case_id": old_case,
                "date_range": old.get(
                    "date_range", ""
                ),
                "category": old.get(
                    "category", "CBRNE"
                ),
                "country": old.get(
                    "country", ""
                ),
                "title_en": (
                    old_en.get("title", "Untitled")
                    if isinstance(old_en, dict)
                    else "Untitled"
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
            str(value or ""),
            quote=True
        )

    findings = "".join(
        f"<li>{esc(item)}</li>"
        for item in report["osint_findings"]
    )

    timeline = "".join(
        (
            "<li>"
            f"<strong>{esc(item['date'])}</strong>"
            f" — {esc(item['event'])}"
            "</li>"
        )
        for item in report["timeline"]
    )

    sources = ""

    for source in data["sources"]:

        parsed = urlparse(source["url"])

        if parsed.scheme != "https":
            continue

        if not parsed.hostname:
            continue

        sources += (
            '<li><a href="'
            + esc(source["url"])
            + '" target="_blank" '
            'rel="noopener noreferrer">'
            + esc(source["title"])
            + "</a> — "
            + esc(source["publisher"])
            + "</li>"
        )

    language_links = """
    <nav>
      <a href="index.html">English</a>
      <a href="index-native.html">Native</a>
      <a href="archive.html">Archive</a>
    </nav>
    """

    return f"""<!DOCTYPE html>
<html lang="{esc(lang)}" dir="{direction}">
<head>
<meta charset="UTF-8">
<meta name="viewport"
content="width=device-width, initial-scale=1">

<meta name="description"
content="{esc(report['executive_summary'][:150])}">

<meta name="robots" content="index,follow">

<title>
{esc(data['case_id'])} — {esc(report['title'])}
</title>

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

@media(max-width:600px) {{
main {{
padding:15px 12px 40px;
}}

header,section {{
padding:17px;
}}
}}
</style>
</head>

<body>
<main>

{language_links}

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

        if not isinstance(entry, dict):
            continue

        case_id = str(
            entry.get("case_id", "")
        )

        if not re.fullmatch(
            r"CASE-\d{4}-W\d{2}",
            case_id
        ):
            continue

        filename = str(
            entry.get("en_file", "")
        )

        expected_filename = (
            f"{case_id.lower()}-en.html"
        )

        if filename != expected_filename:
            continue

        title = html.escape(
            str(
                entry.get(
                    "title_en",
                    "Untitled"
                )
            )
        )

        items.append(
            f'<li><a href="archive/{filename}">'
            f'{html.escape(case_id)} — {title}</a></li>'
        )

    content = "".join(items) or (
        "<li>No archived reports yet.</li>"
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport"
content="width=device-width,initial-scale=1">

<meta name="robots" content="index,follow">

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
# MAIN PIPELINE
# ============================================================

def main():

    log("Starting CBRNE pipeline.")

    if not OPENROUTER_API_KEY:
        raise RuntimeError(
            "OPENROUTER_API_KEY is missing."
        )

    if not OPENROUTER_MODEL:
        raise RuntimeError(
            "OPENROUTER_MODEL is missing."
        )

    log(
        f"Provider: OpenRouter | "
        f"Model: {OPENROUTER_MODEL}"
    )

    ARCHIVE.mkdir(
        parents=True,
        exist_ok=True
    )

    if not MANIFEST.exists():
        write_json(
            MANIFEST,
            []
        )

    now = utc_now()

    case_id, date_range = get_week_stamp(now)

    log(f"Starting {case_id}")

    old = read_json(
        LATEST_JSON,
        {}
    )

    if not isinstance(old, dict):
        old = {}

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

    # Generate and validate everything before
    # modifying the existing published report.

    payload = generate_payload(
        case_id,
        date_range
    )

    english_html = render_report(
        payload,
        "en"
    )

    native_html = render_report(
        payload,
        "native"
    )

    # Preserve the previous issue.

    archive_previous_issue()

    # Publish new report files atomically.

    atomic_write(
        INDEX_EN,
        english_html
    )

    atomic_write(
        INDEX_NATIVE,
        native_html
    )

    write_json(
        LATEST_JSON,
        payload
    )

    manifest = read_json(
        MANIFEST,
        []
    )

    if not isinstance(manifest, list):
        manifest = []

    atomic_write(
        ARCHIVE_HTML,
        render_archive(manifest)
    )

    log("Report generated successfully.")

    log(f"English: {INDEX_EN}")
    log(f"Native: {INDEX_NATIVE}")
    log(f"Archive: {ARCHIVE_HTML}")
    log(f"JSON: {LATEST_JSON}")

    log(
        f"Sources: {len(payload['sources'])}"
    )

    log(
        "CBRNE pipeline completed successfully."
    )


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
