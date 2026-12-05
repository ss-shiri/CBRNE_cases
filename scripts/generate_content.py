import json
import os

from google import genai
from google.genai import types


SCHEMA = {
    "type": "OBJECT",
    "required": [
        "category",
        "severity",
        "confidence",
        "country",
        "region",
        "native_lang_code",
        "native_lang_label",
        "en",
        "native",
    ],
    "properties": {
        "category": {
            "type": "STRING",
            "enum": [
                "Chemical",
                "Biological",
                "Radiological",
                "Nuclear",
                "Explosive",
            ],
        },
        "severity": {
            "type": "STRING",
            "enum": ["Low", "Moderate", "High", "Critical"],
        },
        "confidence": {
            "type": "STRING",
            "enum": ["Low", "Moderate", "High"],
        },
        "country": {"type": "STRING"},
        "region": {"type": "STRING"},
        "native_lang_code": {"type": "STRING"},
        "native_lang_label": {"type": "STRING"},
        "en": {
            "type": "OBJECT",
            "required": [
                "title",
                "executive_summary",
                "technical_analysis",
                "osint_findings",
                "timeline",
            ],
            "properties": {
                "title": {"type": "STRING"},
                "executive_summary": {"type": "STRING"},
                "technical_analysis": {"type": "STRING"},
                "osint_findings": {
                    "type": "ARRAY",
                    "items": {"type": "STRING"},
                },
                "timeline": {
                    "type": "ARRAY",
                    "items": {
                        "type": "OBJECT",
                        "required": ["date", "event"],
                        "properties": {
                            "date": {"type": "STRING"},
                            "event": {"type": "STRING"},
                        },
                    },
                },
            },
        },
        "native": {
            "type": "OBJECT",
            "required": [
                "title",
                "executive_summary",
                "technical_analysis",
                "osint_findings",
                "timeline",
            ],
            "properties": {
                "title": {"type": "STRING"},
                "executive_summary": {"type": "STRING"},
                "technical_analysis": {"type": "STRING"},
                "osint_findings": {
                    "type": "ARRAY",
                    "items": {"type": "STRING"},
                },
                "timeline": {
                    "type": "ARRAY",
                    "items": {
                        "type": "OBJECT",
                        "required": ["date", "event"],
                        "properties": {
                            "date": {"type": "STRING"},
                            "event": {"type": "STRING"},
                        },
                    },
                },
            },
        },
    },
}


def get_research(case_id, date_range):
    client = genai.Client(
        api_key=os.environ["GEMINI_API_KEY"]
    )

    prompt = f"""
You are an independent CBRNE public safety OSINT researcher.

Research period: {date_range}
Case reference: {case_id}

Research public, verifiable developments involving:

- Chemical safety and regulatory incidents
- Biological public health alerts
- Radiological monitoring and incidents
- Nuclear safety and safeguards
- Explosive safety incidents and regulatory developments

Search official sources first:
IAEA, WHO, OPCW, CDC, national regulators,
government agencies and credible news organizations.

Select the most significant verified public-interest
development during the reporting period.

IMPORTANT SAFETY LIMITATIONS:

This is a public safety and governance publication.
Do not provide weapon construction information,
hazardous synthesis instructions, operational methods,
agent production details, or attack-enabling information.

Focus on:
- Public safety
- Incident reporting
- Regulatory response
- Environmental monitoring
- Public health
- Emergency management
- Verified developments

Return a factual research brief.
Clearly distinguish confirmed facts from uncertainty.
Do not invent sources or events.
"""

    response = client.models.generate_content(
        model=os.getenv(
            "GEMINI_MODEL",
            "gemini-2.5-flash"
        ),
        contents=prompt,
        config=types.GenerateContentConfig(
            tools=[
                types.Tool(
                    google_search=types.GoogleSearch()
                )
            ],
            temperature=0.2,
        ),
    )

    if not response.text:
        raise RuntimeError(
            "Google Search research returned no text."
        )

    research_text = response.text

    sources = []

    candidates = response.candidates or []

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
            web = getattr(chunk, "web", None)

            if not web:
                continue

            url = getattr(web, "uri", None)
            title = getattr(web, "title", None)

            if not url or not url.startswith("https://"):
                continue

            if url not in [
                source["url"] for source in sources
            ]:
                sources.append({
                    "title": title or "Source",
                    "url": url,
                    "publisher": "",
                })

    if len(sources) < 2:
        raise RuntimeError(
            "Insufficient verifiable Google Search sources. "
            "Publication stopped."
        )

    return research_text, sources


def generate_structured_report(
    research_text,
    sources,
    case_id,
    date_range,
):
    client = genai.Client(
        api_key=os.environ["GEMINI_API_KEY"]
    )

    source_text = json.dumps(
        sources,
        ensure_ascii=False
    )

    prompt = f"""
Create a bilingual CBRNE public safety OSINT dossier.

CASE: {case_id}
REPORTING PERIOD: {date_range}

RESEARCH MATERIAL:
{research_text}

VERIFIED GOOGLE SEARCH SOURCES:
{source_text}

Requirements:

1. Produce an English report.
2. Produce a native-language report based on the
   primary jurisdiction of the event.
3. Identify the correct ISO 639-1 language code.
4. Use only facts supported by research material.
5. Clearly indicate uncertainty.
6. Do not invent dates, casualties, measurements,
   technical findings or official statements.
7. Do not add sources that are absent from the
   supplied verified source list.
8. Keep technical analysis focused on public safety,
   monitoring, regulation and emergency response.
9. Avoid hazardous operational details.

If evidence is insufficient, explicitly say so.
Do not turn speculation into fact.
"""

    response = client.models.generate_content(
        model=os.getenv(
            "GEMINI_MODEL",
            "gemini-2.5-flash"
        ),
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=SCHEMA,
            temperature=0.1,
        ),
    )

    if not response.text:
        raise RuntimeError(
            "Gemini returned empty structured output."
        )

    try:
        data = json.loads(response.text)
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            "Gemini returned invalid JSON."
        ) from exc

    data["case_id"] = case_id
    data["date_range"] = date_range
    data["sources"] = sources

    return data


def generate_report(case_id, date_range):
    research, sources = get_research(
        case_id,
        date_range
    )

    return generate_structured_report(
        research,
        sources,
        case_id,
        date_range,
    )
