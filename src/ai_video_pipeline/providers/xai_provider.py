# Copyright (C) 2026 Reneê Cruz
# SPDX-License-Identifier: AGPL-3.0-only
# See LICENSE for the complete license text.

from __future__ import annotations

import json

from .base import GenerationRequest
from .xai import GrokResponsesClient


class XAITextProvider:
    """Pipeline adapter that sends generation and localization tasks to xAI."""

    name = "xai"

    def __init__(self, client: GrokResponsesClient) -> None:
        self.client = client
        self.model = client.model
        self.max_calls_per_run = getattr(client, "max_requests_per_run", None)

    def begin_run(self) -> None:
        self.client.reset_run_budget()

    @classmethod
    def from_environment(cls) -> "XAITextProvider":
        return cls(GrokResponsesClient.from_environment())

    def generate(self, request: GenerationRequest) -> str:
        prompt = render_public_task_prompt(request)
        return self.client.generate(prompt)


def render_public_task_prompt(request: GenerationRequest) -> str:
    if request.task == "script.generate":
        instruction = (
            "Create a concise short-form video script for the supplied topic. "
            "Return only one JSON object with exactly these keys: title, locale, scenes. "
            "Use 3 to 5 scenes. Each scene has exactly one key, narration. "
            "Write natural narration in the requested locale. Do not include production "
            "secrets, brands, account information, citations, or markdown."
        )
    elif request.task == "script.regionalize":
        instruction = (
            "Regionalize the supplied script for the target locale. Preserve its meaning "
            "and scene count while adapting wording naturally. Return only one JSON object "
            "with exactly these keys: title, locale, scenes. Each scene has exactly one key, "
            "narration. Do not add production secrets, brands, account information, citations, "
            "or markdown."
        )
    else:
        raise ValueError(f"Unsupported xAI task: {request.task}")
    payload = json.dumps(dict(request.data), ensure_ascii=False, sort_keys=True)
    return f"Pipeline task: {request.task}\n{instruction}\nTask data JSON:\n{payload}"


def create_text_provider(name: str):
    normalized = name.strip().lower()
    if normalized == "mock":
        from .mock import MockTextProvider

        return MockTextProvider()
    if normalized == "xai":
        return XAITextProvider.from_environment()
    raise ValueError("AI provider must be 'mock' or 'xai'.")


