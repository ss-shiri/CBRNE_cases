from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse


class SourceVerifier:
    """Evaluates the quality and metadata completeness of research sources."""

    TRUSTED_DOMAINS: tuple[str, ...] = (
        "who.int",
        "un.org",
        "iaea.org",
        "opcw.org",
        "cdc.gov",
        "europa.eu",
        "gov.uk",
        "pubmed.ncbi.nlm.nih.gov",
    )

    def validate_url(self, url: Any) -> bool:
        if not isinstance(url, str):
            return False

        cleaned = url.strip()
        if not cleaned:
            return False

        try:
            parsed = urlparse(cleaned)
            _ = parsed.port
        except ValueError:
            return False

        return (
            parsed.scheme in ("http", "https")
            and bool(parsed.netloc)
            and bool(parsed.hostname)
            and not parsed.username
            and not parsed.password
        )

    def check_domain(self, url: Any) -> bool:
        if not self.validate_url(url):
            return False

        hostname = (urlparse(str(url).strip()).hostname or "").lower()
        return any(
            hostname == domain or hostname.endswith("." + domain)
            for domain in self.TRUSTED_DOMAINS
        )

    @staticmethod
    def _has_non_empty_str(value: Any) -> bool:
        return isinstance(value, str) and bool(value.strip())

    def verify_metadata(self, source: Any) -> dict[str, Any]:
        if not isinstance(source, dict):
            return {
                "valid": False,
                "missing_fields": ["title", "url", "publisher"],
                "valid_url": False,
                "trusted_domain": False,
                "verified_at": datetime.now(timezone.utc).isoformat(),
            }

        required_fields = ("title", "url", "publisher")
        missing = [
            field
            for field in required_fields
            if not self._has_non_empty_str(source.get(field))
        ]

        raw_url = source.get("url", "")
        valid_url = self.validate_url(raw_url)
        trusted_domain = self.check_domain(raw_url) if valid_url else False

        return {
            "valid": not missing and valid_url,
            "missing_fields": missing,
            "valid_url": valid_url,
            "trusted_domain": trusted_domain,
            "verified_at": datetime.now(timezone.utc).isoformat(),
        }

    def evaluate_source(self, source: Any) -> dict[str, Any]:
        result = self.verify_metadata(source)
        if not isinstance(source, dict):
            result["quality_score"] = 0
            return result

        score = 0

        if result["valid_url"]:
            score += 30

        if result["trusted_domain"]:
            score += 30

        if self._has_non_empty_str(source.get("publisher")):
            score += 15

        published = source.get("published_at") or source.get("publication_date")
        if self._has_non_empty_str(published):
            score += 10

        if self._has_non_empty_str(source.get("author")):
            score += 10

        if self._has_non_empty_str(source.get("title")):
            score += 5

        result["quality_score"] = score
        return result
