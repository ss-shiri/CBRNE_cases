"""
CBRNE event selection module.

Selects documented historical and public-interest events
for research and archival purposes.
"""

from datetime import datetime


class EventSelector:

    CATEGORIES = [
        "Chemical",
        "Biological",
        "Radiological",
        "Nuclear",
        "Explosive",
        "Environmental",
        "Unknown",
    ]

    def __init__(self):
        self.events = []

    def validate_event(self, event):

        required_fields = [
            "title",
            "date",
            "location",
            "category",
            "description",
        ]

        missing = [
            field
            for field in required_fields
            if not event.get(field)
        ]

        return {
            "valid": len(missing) == 0,
            "missing_fields": missing,
        }

    def select_event(self, event):

        validation = self.validate_event(event)

        if not validation["valid"]:
            return {
                "selected": False,
                "reason": "Incomplete event metadata",
                "missing_fields": validation["missing_fields"],
            }

        if event["category"] not in self.CATEGORIES:
            return {
                "selected": False,
                "reason": "Unsupported event category",
            }

        selected = {
            **event,
            "selection_date": datetime.utcnow().isoformat(),
            "status": "Selected for research",
        }

        self.events.append(selected)

        return {
            "selected": True,
            "event": selected,
        }

    def get_events(self, category=None):

        if category is None:
            return self.events

        return [
            event
            for event in self.events
            if event["category"] == category
        ]

    def get_event_count(self):

        return len(self.events)
