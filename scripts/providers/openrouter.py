from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request

from typing import Any
from urllib.parse import urlparse

from config import settings


class OpenRouterError(RuntimeError):
    """Raised when a Gemini API request fails."""


class OpenRouterClient:

    def __init__(self) -> None:

        self.api_key = settings.gemini_api_key
        self.model = settings.gemini_model
        self.timeout = settings.gemini_timeout
        self.max_retries = settings.gemini_max_retries

        self.endpoint = (
            "https://generativelanguage.googleapis.com/"
            "v1beta/models/"
            f"{self.model}:generateContent"
        )

        if not self.api_key:
            raise OpenRouterError(
                "GEMINI_API_KEY is missing."
            )

        if not self.model:
            raise OpenRouterError(
                "GEMINI_MODEL is missing."
            )

    # ================================================
    # REQUEST HEADERS
    # ================================================

    def _headers(self) -> dict[str, str]:

        return {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key,
        }

    # ================================================
    # HTTP REQUEST
    # ================================================

    def _request(
        self,
        payload: dict[str, Any],
    ) -> dict[str, Any]:

        body = json.dumps(
            payload,
            ensure_ascii=False,
        ).encode("utf-8")

        retryable_codes = {
            408,
            425,
            429,
            500,
            502,
            503,
            504,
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
                    f"[GEMINI] Request "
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
                        "Invalid Gemini response structure."
                    )

                if result.get("error"):
                    raise OpenRouterError(
                        f"Gemini API error: {result['error']}"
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
                        5 * (2 ** (attempt - 1)),
                        60,
                    )

                    print(
                        f"[GEMINI] HTTP {exc.code}; "
                        f"retrying in {delay}s.",
                        flush=True,
                    )

                    time.sleep(delay)
                    continue

                raise OpenRouterError(
                    f"Gemini HTTP {exc.code}: "
                    f"{error_body[:2000]}"
                ) from exc

            except (
                urllib.error.URLError,
                TimeoutError,
            ) as exc:

                if attempt < self.max_retries:

                    delay = min(
                        5 * attempt,
                        30,
                    )

                    print(
                        f"[GEMINI] Connection error; "
                        f"retrying in {delay}s.",
                        flush=True,
                    )

                    time.sleep(delay)
                    continue

                raise OpenRouterError(
                    f"Gemini connection failed: {exc}"
                ) from exc

            except json.JSONDecodeError as exc:

                raise OpenRouterError(
                    "Gemini returned invalid JSON."
                ) from exc

        raise OpenRouterError(
            "Maximum Gemini retry attempts exceeded."
        )

    # ================================================
    # MESSAGE CONVERSION
    # ================================================

    @staticmethod
    def _convert_messages(
        messages: list[dict[str, str]],
    ) -> tuple[str, list[dict[str, Any]]]:

        system_parts = []
        contents = []

        for message in messages:

            role = message.get("role", "user")
            content = message.get("content", "")

            if not isinstance(content, str):
                continue

            if role == "system":

                system_parts.append(content)

            elif role in {"user", "assistant"}:

                contents.append({

                    "role": (
                        "model"
                        if role == "assistant"
                        else "user"
                    ),

                    "parts": [
                        {
                            "text": content
                        }
                    ],

                })

        if not contents:
            raise OpenRouterError(
                "No valid messages were provided."
            )

        system_instruction = "\n\n".join(
            system_parts
        )

        return system_instruction, contents

    # ================================================
    # CHAT COMPLETION
    # ================================================

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        web_search: bool = False,
        json_schema: dict[str, Any] | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> dict[str, Any]:

        system_instruction, contents = (
            self._convert_messages(messages)
        )

        generation_config = {

            "temperature": (
                settings.gemini_temperature
                if temperature is None
                else temperature
            ),

            "maxOutputTokens": (
                settings.gemini_max_tokens
                if max_tokens is None
                else max_tokens
            ),

        }

        payload: dict[str, Any] = {

            "contents": contents,

            "generationConfig": generation_config,

        }

        if system_instruction:

            payload["systemInstruction"] = {
                "parts": [
                    {
                        "text": system_instruction
                    }
                ]
            }

        # Google Search Grounding

        if web_search:

            if not settings.web_search_enabled:

                raise OpenRouterError(
                    "Web Search is disabled."
                )

            payload["tools"] = [
                {
                    "google_search": {}
                }
            ]

        # Structured JSON output

        if json_schema is not None:

            generation_config["responseMimeType"] = (
                "application/json"
            )

            generation_config["responseSchema"] = (
                json_schema
            )

        response = self._request(payload)

        return self._normalize_response(response)

    # ================================================
    # RESPONSE NORMALIZATION
    # ================================================

    @staticmethod
    def _normalize_response(
        response: dict[str, Any],
    ) -> dict[str, Any]:

        candidates = response.get("candidates", [])

        if not isinstance(candidates, list) or not candidates:

            raise OpenRouterError(
                "Gemini returned no candidates."
            )

        candidate = candidates[0]

        if not isinstance(candidate, dict):

            raise OpenRouterError(
                "Invalid Gemini candidate."
            )

        finish_reason = candidate.get(
            "finishReason",
            "",
        )

        if finish_reason == "MAX_TOKENS":

            raise OpenRouterError(
                "Gemini response was truncated "
                "because the output token limit was reached."
            )

        content = candidate.get("content", {})

        if not isinstance(content, dict):

            raise OpenRouterError(
                "Invalid Gemini content structure."
            )

        parts = content.get("parts", [])

        text_content = "".join(

            part.get("text", "")

            for part in parts

            if isinstance(part, dict)
            and isinstance(part.get("text"), str)

        )

        if not text_content.strip():

            raise OpenRouterError(
                "Gemini returned empty content."
            )

        annotations = []

        grounding = candidate.get(
            "groundingMetadata",
            {},
        )

        if isinstance(grounding, dict):

            chunks = grounding.get(
                "groundingChunks",
                [],
            )

            for chunk in chunks:

                if not isinstance(chunk, dict):
                    continue

                web = chunk.get("web", {})

                if not isinstance(web, dict):
                    continue

                url = web.get("uri", "")

                if not isinstance(url, str):
                    continue

                title = web.get(
                    "title",
                    "Web Search Result",
                )

                annotations.append({

                    "url_citation": {

                        "url": url,

                        "title": title,

                    }

                })

        return {

            "choices": [

                {

                    "finish_reason": (
                        "length"
                        if finish_reason == "MAX_TOKENS"
                        else "stop"
                    ),

                    "message": {

                        "role": "assistant",

                        "content": text_content,

                        "annotations": annotations,

                    },

                }

            ],

            "usage": response.get(
                "usageMetadata",
                {},
            ),

        }

    # ================================================
    # EXTRACT MESSAGE
    # ================================================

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
                "Response was truncated."
            )

        message = choice.get("message")

        if not isinstance(message, dict):

            raise OpenRouterError(
                "Response contains no valid message."
            )

        return message

    # ================================================
    # EXTRACT CONTENT
    # ================================================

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

    # ================================================
    # EXTRACT SOURCES
    # ================================================

    @staticmethod
    def extract_sources(
        message: dict[str, Any],
    ) -> list[dict[str, str]]:

        annotations = message.get(
            "annotations",
            [],
        )

        if not isinstance(annotations, list):
            return []

        sources = []
        seen = set()

        for annotation in annotations:

            if not isinstance(annotation, dict):
                continue

            citation = annotation.get(
                "url_citation"
            )

            if not isinstance(citation, dict):
                continue

            url = citation.get("url", "")

            if not isinstance(url, str):
                continue

            url = url.strip()

            try:

                parsed = urlparse(url)

                if (
                    parsed.scheme != "https"
                    or not parsed.hostname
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

    # ================================================
    # GENERATE JSON
    # ================================================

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

        message = self.extract_message(
            response
        )

        content = self.extract_content(
            message
        )

        try:

            data = json.loads(content)

        except json.JSONDecodeError as exc:

            raise OpenRouterError(
                "Gemini did not return valid JSON."
            ) from exc

        if not isinstance(data, dict):

            raise OpenRouterError(
                "Generated JSON must be an object."
            )

        return data, message


# ================================================
# CLIENT INSTANCE
# ================================================

client = OpenRouterClient
