# Copyright (C) 2026 Reneê Cruz
# SPDX-License-Identifier: AGPL-3.0-only
# See LICENSE for the complete license text.

from __future__ import annotations

import json
import os
import socket
import time
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

RESPONSES_URL = "https://api.x.ai/v1/responses"
DEFAULT_MODEL = "grok-4.7"
DEFAULT_MAX_OUTPUT_TOKENS = 1200
MIN_MAX_OUTPUT_TOKENS = 128
HARD_MAX_OUTPUT_TOKENS = 8192
DEFAULT_MAX_CALLS_PER_RUN = 10
HARD_MAX_CALLS_PER_RUN = 20


class ProviderError(RuntimeError):
    """Normalized provider failure without response bodies or credentials."""

    def __init__(self, code: str, message: str, *, status_code: int | None = None, retryable: bool = False) -> None:
        super().__init__(message)
        self.code = code
        self.status_code = status_code
        self.retryable = retryable


class GrokResponsesClient:
    """Opt-in client for caller-supplied text using xAI's Responses API."""

    def __init__(
        self,
        api_key: str,
        *,
        model: str = DEFAULT_MODEL,
        timeout_seconds: float = 30,
        opener: Callable = urlopen,
        sleeper: Callable[[float], None] = time.sleep,
        max_retries: int = 1,
        max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS,
        max_requests_per_run: int = DEFAULT_MAX_CALLS_PER_RUN,
    ) -> None:
        if not api_key or not api_key.strip():
            raise ValueError("An XAI_API_KEY value is required to use the Grok adapter.")
        if not model or not model.strip():
            raise ValueError("The model name must not be empty.")
        if not 0 < float(timeout_seconds) <= 120:
            raise ValueError("timeout_seconds must be greater than 0 and at most 120.")
        if max_retries not in (0, 1):
            raise ValueError("max_retries must be 0 or 1.")
        self.max_output_tokens = _bounded_integer(
            max_output_tokens, "XAI_MAX_OUTPUT_TOKENS", MIN_MAX_OUTPUT_TOKENS, HARD_MAX_OUTPUT_TOKENS
        )
        self.max_requests_per_run = _bounded_integer(
            max_requests_per_run, "XAI_MAX_CALLS_PER_RUN", 1, HARD_MAX_CALLS_PER_RUN
        )
        self._requests_sent = 0
        self._api_key = api_key.strip()
        self.model = model.strip()
        self.timeout_seconds = float(timeout_seconds)
        self._opener = opener
        self._sleeper = sleeper
        self.max_retries = max_retries

    @classmethod
    def from_environment(cls, environ: dict[str, str] | None = None) -> "GrokResponsesClient":
        values = os.environ if environ is None else environ
        try:
            timeout = float(values.get("XAI_TIMEOUT_SECONDS", "30"))
            max_output_tokens = int(values.get("XAI_MAX_OUTPUT_TOKENS", str(DEFAULT_MAX_OUTPUT_TOKENS)))
            max_calls = int(values.get("XAI_MAX_CALLS_PER_RUN", str(DEFAULT_MAX_CALLS_PER_RUN)))
        except (TypeError, ValueError) as exc:
            raise ValueError("xAI timeout and usage limit settings must be numeric integers where required.") from exc
        return cls(
            values.get("XAI_API_KEY", ""),
            model=values.get("XAI_MODEL", DEFAULT_MODEL),
            timeout_seconds=timeout,
            max_output_tokens=max_output_tokens,
            max_requests_per_run=max_calls,
        )

    def reset_run_budget(self) -> None:
        """Reset the physical HTTP-attempt counter at the start of one pipeline run."""
        self._requests_sent = 0

    def generate(self, prompt: str) -> str:
        if not prompt or not prompt.strip():
            raise ValueError("Prompt must not be empty.")
        body = json.dumps({
            "model": self.model,
            "input": prompt,
            "store": False,
            "max_output_tokens": self.max_output_tokens,
        }).encode("utf-8")
        request = Request(
            RESPONSES_URL,
            data=body,
            headers={"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"},
            method="POST",
        )
        attempt = 0
        while True:
            if self._requests_sent >= self.max_requests_per_run:
                raise ProviderError(
                    "request_budget_exhausted",
                    "xAI request limit for this pipeline run was reached before sending another request.",
                    retryable=False,
                )
            self._requests_sent += 1
            try:
                with self._opener(request, timeout=self.timeout_seconds) as response:
                    status_code = getattr(response, "status", 200)
                    response_bytes = response.read()
                if status_code < 200 or status_code >= 300:
                    raise ProviderError("http_error", f"xAI returned HTTP {status_code}.", status_code=status_code)
                return self._extract_text(response_bytes)
            except HTTPError as exc:
                status = int(exc.code)
                headers = exc.headers or {}
                retry_after = self._retry_after_seconds(headers.get("Retry-After"))
                exc.close()
                if status == 429 and attempt < self.max_retries:
                    attempt += 1
                    self._sleeper(retry_after)
                    continue
                if status in (401, 403):
                    raise ProviderError(
                        "authentication_failed", f"xAI rejected the request with HTTP {status}.", status_code=status
                    ) from None
                if status == 429:
                    raise ProviderError(
                        "rate_limited", "xAI rate-limited the request; no additional retry was made.",
                        status_code=status, retryable=True,
                    ) from None
                raise ProviderError(
                    "http_error", f"xAI returned HTTP {status}; response details were not logged.",
                    status_code=status, retryable=False,
                ) from None
            except TimeoutError:
                raise ProviderError(
                    "timeout", "The xAI request timed out; its completion status is unknown.", retryable=False
                ) from None
            except URLError as exc:
                if isinstance(exc.reason, (TimeoutError, socket.timeout)):
                    code = "timeout"
                    message = "The xAI request timed out; its completion status is unknown."
                else:
                    code = "network_error"
                    message = "The xAI request failed before a response was received."
                raise ProviderError(code, message, retryable=False) from None

    @staticmethod
    def _retry_after_seconds(value: str | None) -> float:
        try:
            return min(2.0, max(0.0, float(value))) if value is not None else 1.0
        except (TypeError, ValueError):
            return 1.0

    @staticmethod
    def _extract_text(response_bytes: bytes) -> str:
        try:
            payload = json.loads(response_bytes.decode("utf-8"))
            if payload.get("status") not in (None, "completed"):
                raise ProviderError(
                    "incomplete_response", "xAI returned a response that was not completed.", retryable=False
                )
            chunks = []
            for item in payload.get("output", []):
                if item.get("type") == "message":
                    for part in item.get("content", []):
                        if part.get("type") == "output_text" and isinstance(part.get("text"), str):
                            chunks.append(part["text"])
            result = "\n".join(chunk for chunk in chunks if chunk).strip()
            if not result:
                raise ProviderError("invalid_response", "xAI returned no output text.", retryable=False)
            return result
        except ProviderError:
            raise
        except (json.JSONDecodeError, UnicodeDecodeError, TypeError, KeyError, AttributeError):
            raise ProviderError(
                "invalid_response", "xAI returned a response that did not match the expected text format."
            ) from None


def _bounded_integer(value: int, name: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise ValueError(f"{name} must be an integer from {minimum} to {maximum}.")
    return value
