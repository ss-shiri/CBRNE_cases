"""
Public web search module.

Uses a configurable search API to retrieve public research sources.
"""

import os
import requests


class WebSearch:

    def __init__(self):
        self.api_url = os.getenv("SEARCH_API_URL")
        self.api_key = os.getenv("SEARCH_API_KEY")

    def search(self, query, limit=10):

        if not self.api_url or not self.api_key:
            raise RuntimeError(
                "SEARCH_API_URL and SEARCH_API_KEY must be configured."
            )

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Search query cannot be empty.")

        limit = max(1, min(int(limit), 20))

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "query": query,
            "limit": limit,
        }

        response = requests.post(
            self.api_url,
            headers=headers,
            json=payload,
            timeout=30
        )

        response.raise_for_status()

        data = response.json()

        return data.get("results", [])
