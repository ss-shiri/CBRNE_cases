from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

from typing import Any

from config import settings


class OpenRouterError(RuntimeError):
    """Raised when an OpenRouter request fails."""


class OpenRouterClient:
    def __init__(self) -> None:
        self.api_key = settings.openrouter_api_key
        self.model = settings.openrouter_model
        self.endpoint = settings.openrouter_url
        self.timeout = settings.openrouter_timeout
        self.max_retries = settings.openrouter_max_retries

        if not self.api_key:
            raise OpenRouterError(
                "OPENROUTER_API_KEY is missing."
            )

        if not self.model:
            raise OpenRouterError(
                "OPENROUTER_MODEL is missing."
            )

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": settings.site_url,
            "X-Title": settings.app_name,
        }

    def _request(
        self,
        payload: dict[str, Any],
    ) -> dict[str, Any]:

        body = json.dumps(
            payload,
            ensure_ascii=False,
        ).encode("utf-8")

        retryable_codes = {
            408, 425, 429,
            500, 502, 503, 504,
        }

        for attempt in range(
            1,
            self.max_retries + 1,
        ):
            request = urllib.request.Request(
                self.endpoint,
                data=body,
                headers=self._headers(),
                method="POST",
            )

            try:
                print(
                    f"[OPENROUTER] Request "
                    f"{attempt}/{self.max_retries}",
                    flush=True,
                )

                with urllib.request.urlopen(
                    request,
                    timeout=self.timeout,
                ) as response:

                    result = json.loads(
                        response.read().decode("utf-8")
                    )

                if not isinstance(result, dict):
                    raise OpenRouterError(
                        "Invalid API response structure."
                    )

                if result.get("error"):
                    raise OpenRouterError(
                        f"API error: {result['error']}"
                    )

                return result

            except urllib.error.HTTPError as exc:
                error_body = exc.read().decode(
                    "utf-8",
                    errors="replace",
                )

                if (
                    exc.code in retryable_codes
                    and attempt < self.max_retries
                ):
                    delay = min(
                        10 * (2 ** (attempt - 1)),
                        90,
                    )

                    print(
                        f"[OPENROUTER] HTTP {exc.code}; "
                        f"retrying in {delay}s.",
                        flush=True,
                    )

                    time.sleep(delay)
                    continue

                raise OpenRouterError(
                    f"HTTP {exc.code}: "
                    f"{error_body[:2000]}"
                ) from exc

            except (
                urllib.error.URLError,
                TimeoutError,
            ) as exc:

                if attempt < self.max_retries:
                    delay = min(
                        10 * attempt,
                        60,
                    )

                    print(
                        f"[OPENROUTER] Connection error; "
                        f"retrying in {delay}s.",
                        flush=True,
                    )

                    time.sleep(delay)
                    continue

                raise OpenRouterError(
                    f"Connection failed: {exc}"
                ) from exc

            except json.JSONDecodeError as exc:
                raise OpenRouterError(
                    "OpenRouter returned invalid JSON."
                ) from exc

        raise OpenRouterError(
            "Maximum retry attempts exceeded."
        )

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        web_search: bool = False,
        json_schema: dict[str, Any] | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> dict[str, Any]:

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": (
                settings.openrouter_temperature
                if temperature is None
                else temperature
            ),
            "max_tokens": (
                settings.openrouter_max_tokens
                if max_tokens is None
                else max_tokens
            ),
        }

        if web_search:
            if not settings.web_search_enabled:
                raise OpenRouterError(
                    "Web Search is disabled."
                )

            tool: dict[str, Any] = {
                "type": "openrouter:web_search",
                "parameters": {
                    "max_results": (
                        settings.web_search_max_results
                    ),
                },
            }

            if settings.web_search_engine != "auto":
                tool["parameters"]["engine"] = (
                    settings.web_search_engine
                )

            payload["tools"] = [tool]

        if json_schema is not None:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": json_schema,
            }

        return self._request(payload)

    @staticmethod
    def extract_message(
        response: dict[str, Any],
    ) -> dict[str, Any]:

        choices = response.get("choices")

        if not isinstance(choices, list) or not choices:
            raise OpenRouterError(
                "Response contains no choices."
            )

        choice = choices[0]

        if not isinstance(choice, dict):
            raise OpenRouterError(
                "Invalid response choice."
            )

        if choice.get("finish_reason") == "length":
            raise OpenRouterError(
                "Response was truncated because the token limit "
                "was reached."
            )

        message = choice.get("message")

        if not isinstance(message, dict):
            raise OpenRouterError(
                "Response contains no valid message."
            )

        return message

    @staticmethod
    def extract_content(
        message: dict[str, Any],
    ) -> str:

        content = message.get("content")

        if isinstance(content, str):
            result = content

        elif isinstance(content, list):
            result = "".join(
                item.get("text", "")
                for item in content
                if isinstance(item, dict)
                and isinstance(item.get("text"), str)
            )

        else:
            result = ""

        if not result.strip():
            raise OpenRouterError(
                "Model returned empty content."
            )

        return result.strip()

    @staticmethod
    def extract_sources(
        message: dict[str, Any],
    ) -> list[dict[str, str]]:
        """
        Extract URLs explicitly returned as citation annotations.

        Citation presence establishes provenance of the URL,
        not independent verification of its contents.
        """

        annotations = message.get("annotations", [])

        if not isinstance(annotations, list):
            return []

        sources = []
        seen = set()

        for annotation in annotations:
            if not isinstance(annotation, dict):
                continue

            citation = annotation.get("url_citation")

            if not isinstance(citation, dict):
                continue

            url = citation.get("url", "")

            if not isinstance(url, str):
                continue

            url = url.strip()

            if not url.startswith("https://"):
                continue

            from urllib.parse import urlparse

            try:
                parsed = urlparse(url)

                if (
                    not parsed.hostname
                    or parsed.username
                    or parsed.password
                ):
                    continue

                _ = parsed.port

            except ValueError:
                continue

            normalized = url.rstrip("/").casefold()

            if normalized in seen:
                continue

            seen.add(normalized)

            title = citation.get(
                "title",
                "Web Search Result",
            )

            if not isinstance(title, str):
                title = "Web Search Result"

            sources.append({
                "title": title[:300],
                "url": url,
                "publisher": parsed.hostname,
                "language_label": "Original",
            })

        return sources

    def generate_json(
        self,
        messages: list[dict[str, str]],
        schema: dict[str, Any],
        *,
        web_search: bool = False,
        temperature: float = 0.2,
        max_tokens: int | None = None,
    ) -> tuple[dict[str, Any], dict[str, Any]]:

        response = self.chat(
            messages,
            web_search=web_search,
            json_schema=schema,
            temperature=temperature,
            max_tokens=max_tokens,
        )

        message = self.extract_message(response)
        content = self.extract_content(message)

        try:
            data = json.loads(content)
        except json.JSONDecodeError as exc:
            raise OpenRouterError(
                "Model did not return valid JSON."
            ) from exc

        if not isinstance(data, dict):
            raise OpenRouterError(
                "Generated JSON must be an object."
            )

        return data, message


client = OpenRouterClient
