from __future__ import annotations

import os
from typing import Any
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
load_dotenv(os.path.join(ROOT_DIR, ".env"), override=False)


class WebSearchError(RuntimeError):
    """Raised when a public web search request fails."""


class WebSearch:
    """Public web search client using a configurable search endpoint."""

    def __init__(
        self,
        api_url: str | None = None,
        api_key: str | None = None,
        timeout: int = 30,
    ) -> None:
        self.api_url = (
            api_url if api_url is not None else os.getenv("SEARCH_API_URL", "")
        ).strip()
        self.api_key = (
            api_key if api_key is not None else os.getenv("SEARCH_API_KEY", "")
        ).strip()
        self.timeout = max(5, min(int(timeout), 120))

    def _validate_config(self) -> None:
        if not self.api_url or not self.api_key:
            raise WebSearchError(
                "SEARCH_API_URL and SEARCH_API_KEY must be configured."
            )

        parsed = urlparse(self.api_url)
        if parsed.scheme != "https" or not parsed.netloc:
            raise WebSearchError(
                "SEARCH_API_URL must be a valid HTTPS URL."
            )

    @staticmethod
    def _extract_results(payload: Any) -> list[dict[str, Any]]:
        raw_items: Any = []

        if isinstance(payload, list):
            raw_items = payload
        elif isinstance(payload, dict):
            for key in ("results", "data", "organic", "items"):
                candidate = payload.get(key)
                if isinstance(candidate, list):
                    raw_items = candidate
                    break

        if not isinstance(raw_items, list):
            return []

        return [item for item in raw_items if isinstance(item, dict)]

    def search(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        self._validate_config()

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Search query cannot be empty.")

        try:
            bounded_limit = max(1, min(int(limit), 20))
        except (TypeError, ValueError) as exc:
            raise ValueError("Search limit must be an integer.") from exc

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        payload = {
            "query": query.strip(),
            "limit": bounded_limit,
        }

        try:
            response = requests.post(
                self.api_url,
                headers=headers,
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            data = response.json()
        except requests.RequestException as exc:
            raise WebSearchError(f"Search API request failed: {exc}") from exc
        except ValueError as exc:
            raise WebSearchError("Search API returned invalid JSON.") from exc

        return self._extract_results(data)[:bounded_limit]
