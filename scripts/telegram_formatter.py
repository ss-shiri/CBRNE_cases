import html


def esc(value):
    return html.escape(str(value or ""))


def split_message(text, limit=3800):

    chunks = []

    while len(text) > limit:

        position = text.rfind(
            "\n",
            0,
            limit
        )

        if position < limit // 2:
            position = limit

        chunks.append(
            text[:position]
        )

        text = text[position:].lstrip()

    if text:
        chunks.append(text)

    return chunks


def format_telegram_report(
    data,
    language="en",
    site_url="",
):

    report = data[language]

    case_id = esc(data["case_id"])
    category = esc(data["category"].upper())
    severity = esc(data["severity"].upper())
    confidence = esc(data["confidence"].upper())

    title = esc(report["title"])

    country = esc(data["country"])
    region = esc(data["region"])

    date_range = esc(data["date_range"])

    summary = esc(
        report["executive_summary"]
    )

    analysis = esc(
        report["technical_analysis"]
    )

    output = []

    output.append(
        "<b>━━━━━━━━━━━━━━━━━━━━</b>"
    )

    output.append(
        "<b>CBRNE INTELLIGENCE</b>"
    )

    output.append(
        "<b>WEEKLY OSINT DOSSIER</b>"
    )

    output.append(
        "<b>━━━━━━━━━━━━━━━━━━━━</b>\n"
    )

    output.append(
        f"<b>{case_id}</b>"
    )

    output.append(
        f"<b>{title}</b>\n"
    )

    output.append(
        f"<b>CATEGORY:</b> {category}"
    )

    output.append(
        f"<b>SEVERITY:</b> {severity}"
    )

    output.append(
        f"<b>CONFIDENCE:</b> {confidence}\n"
    )

    output.append(
        f"<b>LOCATION:</b> {country}, {region}"
    )

    output.append(
        f"<b>PERIOD:</b> {date_range}\n"
    )

    output.append(
        "<b>EXECUTIVE SUMMARY</b>"
    )

    output.append(summary + "\n")

    output.append(
        "<b>TECHNICAL & SAFETY ASSESSMENT</b>"
    )

    output.append(analysis + "\n")

    output.append(
        "<b>KEY OSINT FINDINGS</b>"
    )

    for finding in report["osint_findings"]:
        output.append(
            "• " + esc(finding)
        )

    output.append(
        "\n<b>CHRONOLOGY</b>"
    )

    for item in report["timeline"]:

        output.append(
            f"• <b>{esc(item['date'])}</b> — "
            f"{esc(item['event'])}"
        )

    output.append(
        "\n<b>VERIFIED SOURCES</b>"
    )

    for index, source in enumerate(
        data["sources"],
        start=1
    ):

        url = esc(source["url"])
        source_title = esc(source["title"])

        output.append(
            f'{index}. <a href="{url}">'
            f'{source_title}</a>'
        )

    if site_url:

        output.append(
            "\n<b>FULL DOSSIER</b>"
        )

        page = (
            f"{site_url}/archive/"
            f"{data['case_id'].lower()}-en.html"
            if language == "en"
            else (
                f"{site_url}/archive/"
                f"{data['case_id'].lower()}-"
                f"{esc(data['native_lang_code'])}.html"
            )
        )

        output.append(
            f'<a href="{page}">Read Full Report</a>'
        )

    output.append(
        "\n<i>Open-source analysis. "
        "Public safety and monitoring purposes only.</i>"
    )

    return split_message(
        "\n".join(output)
    )
