"""
Source verification module.

Evaluates the quality and completeness of research sources.
"""

from urllib.parse import urlparse
from datetime import datetime


class SourceVerifier:

    TRUSTED_DOMAINS = [
        "who.int",
        "un.org",
        "iaea.org",
        "opcw.org",
        "cdc.gov",
        "europa.eu",
        "gov.uk",
        "pubmed.ncbi.nlm.nih.gov",
    ]

    def validate_url(self, url):

        if not isinstance(url, str):
            return False

        parsed = urlparse(url)

        return (
            parsed.scheme in ("http", "https")
            and bool(parsed.netloc)
            and bool(parsed.hostname)
        )

    def check_domain(self, url):

        if not self.validate_url(url):
            return False

        hostname = urlparse(url).hostname.lower()

        return any(
            hostname == domain
            or hostname.endswith("." + domain)
            for domain in self.TRUSTED_DOMAINS
        )

    def verify_metadata(self, source):

        required_fields = [
            "title",
            "url",
            "publisher",
        ]

        missing = [
            field
            for field in required_fields
            if not source.get(field)
        ]

        valid_url = self.validate_url(
            source.get("url", "")
        )

        trusted_domain = (
            self.check_domain(source.get("url", ""))
            if valid_url else False
        )

        return {
            "valid": not missing and valid_url,
            "missing_fields": missing,
            "valid_url": valid_url,
            "trusted_domain": trusted_domain,
            "verified_at": datetime.utcnow().isoformat(),
        }

    def evaluate_source(self, source):

        result = self.verify_metadata(source)

        score = 0

        if result["valid_url"]:
            score += 30

        if result["trusted_domain"]:
            score += 30

        if source.get("publisher"):
            score += 15

        if source.get("publication_date"):
            score += 10

        if source.get("author"):
            score += 10

        if source.get("title"):
            score += 5

        result["quality_score"] = score

        return result
