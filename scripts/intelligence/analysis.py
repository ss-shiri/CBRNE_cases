"""
CBRNE research analysis module.

Performs descriptive analysis of documented events.
Does not perform operational threat assessment.
"""

from collections import Counter
from datetime import datetime


class EventAnalyzer:

    def __init__(self):
        self.analysis_results = []

    def analyze_event(self, event):

        if not isinstance(event, dict):
            raise TypeError("Event must be a dictionary.")

        category = event.get(
            "category",
            "Unknown"
        )

        description = event.get(
            "description",
            ""
        )

        sources = event.get(
            "sources",
            []
        )

        missing_information = []

        required_fields = [
            "title",
            "date",
            "location",
            "description",
        ]

        for field in required_fields:

            if not event.get(field):
                missing_information.append(field)

        result = {
            "event_title": event.get("title", "Unknown"),
            "category": category,
            "description_length": len(description),
            "source_count": len(sources),
            "missing_information": missing_information,
            "data_completeness": round(
                (
                    len(required_fields)
                    - len(missing_information)
                ) / len(required_fields) * 100,
                2
            ),
            "analysis_date": datetime.utcnow().isoformat(),
        }

        self.analysis_results.append(result)

        return result

    def analyze_collection(self, events):

        category_counts = Counter(
            event.get("category", "Unknown")
            for event in events
        )

        return {
            "total_events": len(events),
            "category_distribution": dict(category_counts),
            "analysis_date": datetime.utcnow().isoformat(),
        }

    def get_analysis_history(self):

        return self.analysis_results
