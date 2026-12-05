import html

from urllib.parse import urlparse


TELEGRAM_MESSAGE_LIMIT = 3800
TELEGRAM_FRAGMENT_LIMIT = 3000


def esc(value):
    """Escape text for Telegram HTML parse mode."""
    return html.escape(str(value or ""), quote=True)


def valid_https_url(value):
    """Return a safe HTTPS URL, or None if invalid."""
    url = str(value or "").strip()

    if not url or len(url) > 1800:
        return None

    try:
        parsed = urlparse(url)
    except ValueError:
        return None

    if (
        parsed.scheme.lower() != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
    ):
        return None

    return url


def split_message(fragments, limit=TELEGRAM_MESSAGE_LIMIT):
    """
    Pack complete HTML fragments into messages without splitting tags.

    Each fragment must be a complete, independently valid HTML fragment.
    """
    chunks = []
    current = []

    for fragment in fragments:
        fragment = str(fragment)

        if len(fragment) > limit:
            raise ValueError(
                "A Telegram HTML fragment exceeds the message limit."
            )

        separator_length = 1 if current else 0
        current_length = sum(len(item) for item in current)
        projected_length = (
            current_length
            + separator_length
            + len(fragment)
        )

        if current and projected_length > limit:
            chunks.append("\n".join(current))
            current = [fragment]
        else:
            current.append(fragment)

    if current:
        chunks.append("\n".join(current))

    return chunks


def format_telegram_report(
    data,
    language="en",
    site_url=""
):
    if language not in ("en", "native"):
        raise ValueError(
            "language must be 'en' or 'native'."
        )

    if not isinstance(data, dict):
        raise ValueError("Report data must be a dictionary.")

    report = data.get(language)
    if not isinstance(report, dict):
        raise ValueError(
            f"Missing or invalid {language} report."
        )

    native = language == "native"

    def text(value, default=""):
        if value is None or isinstance(value, (dict, list)):
            return default
        return str(value).strip() or default

    labels = report.get("ui_labels", {}) if native else {}
    if not isinstance(labels, dict):
        labels = {}

    def label(key, fallback):
        return text(labels.get(key), fallback)

    fragments = []

    def add_text(value, tag=None):
        """
        Escape and split plain text into complete, bounded HTML fragments.
        Splitting happens before adding HTML tags, so tags remain intact.
        """
        remaining = str(value or "")

        if not remaining:
            return

        while remaining:
            opening = f"<{tag}>" if tag else ""
            closing = f"</{tag}>" if tag else ""
            available = TELEGRAM_FRAGMENT_LIMIT - len(opening) - len(closing)

            low = 1
            high = len(remaining)
            best = 0

            while low <= high:
                middle = (low + high) // 2
                escaped_length = len(
                    html.escape(remaining[:middle], quote=True)
                )

                if escaped_length <= available:
                    best = middle
                    low = middle + 1
                else:
                    high = middle - 1

            if best == 0:
                raise ValueError(
                    "Unable to split text within Telegram's message limit."
                )

            # Prefer a word or line boundary where practical.
            if best < len(remaining):
                boundary = max(
                    remaining.rfind("\n", 0, best),
                    remaining.rfind(" ", 0, best)
                )
                if boundary >= best // 2:
                    best = boundary + 1

            piece = remaining[:best]
            remaining = remaining[best:].lstrip()

            escaped_piece = html.escape(piece, quote=True)
            fragments.append(
                f"{opening}{escaped_piece}{closing}"
            )

    def add_link(title, url):
        safe_url = valid_https_url(url)
        if not safe_url:
            return

        escaped_url = html.escape(safe_url, quote=True)
        escaped_title = html.escape(
            text(title, "Source"),
            quote=True
        )
        fragment = f'<a href="{escaped_url}">{escaped_title}</a>'

        if len(fragment) <= TELEGRAM_FRAGMENT_LIMIT:
            fragments.append(fragment)

    def add_blank():
        if fragments and fragments[-1] != "":
            fragments.append("")

    case_id = text(data.get("case_id"), "Unknown case")
    title = text(report.get("title"), "Untitled report")
    category = text(data.get("category"), "Unknown").upper()
    severity = text(data.get("severity"), "Unknown").upper()
    confidence = text(data.get("confidence"), "Unknown").upper()
    country = text(data.get("country"), "Unknown")
    region = text(data.get("region"), "Unknown")
    date_range = text(data.get("date_range"), "Unknown")

    # Header and metadata.
    add_text("━━━━━━━━━━━━━━━━━━━━", tag="b")
    add_text("CBRNE INTELLIGENCE", tag="b")
    add_text("WEEKLY OSINT DOSSIER", tag="b")
    add_text("━━━━━━━━━━━━━━━━━━━━", tag="b")
    add_blank()

    add_text(case_id, tag="b")
    add_text(title, tag="b")
    add_blank()

    add_text(f"{label('domain', 'CATEGORY').upper()}: {category}")
    add_text(
        f"{label('severity', 'SEVERITY').upper()}: {severity}"
    )
    add_text(
        f"{label('confidence', 'CONFIDENCE').upper()}: "
        f"{confidence}"
    )
    add_text(
        f"{label('location', 'LOCATION').upper()}: "
        f"{country}, {region}"
    )
    add_text(
        f"{label('period', 'PERIOD').upper()}: {date_range}"
    )

    # Main report sections.
    sections = (
        (
            label("executive_summary", "EXECUTIVE SUMMARY"),
            report.get("executive_summary")
        ),
        (
            label(
                "technical_analysis",
                "TECHNICAL & SAFETY ASSESSMENT"
            ),
            report.get("technical_analysis")
        )
    )

    for heading, content in sections:
        add_blank()
        add_text(heading.upper(), tag="b")
        add_text(text(content, "Not provided."))

    # Findings.
    findings = report.get("osint_findings", [])
    if not isinstance(findings, list):
        findings = []

    add_blank()
    add_text(
        label("osint_findings", "KEY OSINT FINDINGS").upper(),
        tag="b"
    )

    for finding in findings[:8]:
        finding_text = text(finding)
        if finding_text:
            add_text(f"• {finding_text}")

    # Timeline.
    timeline = report.get("timeline", [])
    if not isinstance(timeline, list):
        timeline = []

    if timeline:
        add_blank()
        add_text(label("timeline", "CHRONOLOGY").upper(), tag="b")

        for item in timeline[:6]:
            if not isinstance(item, dict):
                continue

            event_date = text(item.get("date"))
            event = text(item.get("event"))

            if event_date or event:
                add_text(f"• {event_date} — {event}".strip(" —"))

    # Sources: only include valid HTTPS links.
    sources = data.get("sources", [])
    if not isinstance(sources, list):
        sources = []

    source_links = []
    seen_urls = set()

    for source in sources:
        if not isinstance(source, dict):
            continue

        url = valid_https_url(source.get("url"))
        if not url or url in seen_urls:
            continue

        seen_urls.add(url)
        source_links.append(
            (text(source.get("title"), "Source"), url)
        )

    if source_links:
        add_blank()
        add_text(
            label("sources_and_docs", "VERIFIED SOURCES").upper(),
            tag="b"
        )

        for index, (source_title, url) in enumerate(
            source_links[:8],
            start=1
        ):
            add_text(f"{index}.")
            add_link(source_title, url)

    # Link to the current published report. Historical archive filenames
    # are not assumed because the current report may not be archived yet.
    safe_site_url = valid_https_url(site_url) if site_url else None

    if safe_site_url:
        page_name = (
            "index-native.html"
            if native
            else "index.html"
        )
        page_url = f"{safe_site_url}/{page_name}"

        add_blank()
        add_text(
            label("full_dossier", "FULL DOSSIER").upper(),
            tag="b"
        )
        add_link(
            label("read_full_report", "Read full report"),
            page_url
        )

    add_blank()
    add_text(
        "Open-source analysis. Public safety and monitoring purposes only.",
        tag="i"
    )

    # Empty fragments are used only for spacing; remove repeated/edge blanks.
    cleaned_fragments = []
    for fragment in fragments:
        if fragment == "" and (
            not cleaned_fragments
            or cleaned_fragments[-1] == ""
        ):
            continue
        cleaned_fragments.append(fragment)

    while cleaned_fragments and cleaned_fragments[-1] == "":
        cleaned_fragments.pop()

    return split_message(
        cleaned_fragments,
        limit=TELEGRAM_MESSAGE_LIMIT
    )
