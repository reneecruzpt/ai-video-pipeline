# Copyright (C) 2026 Reneê Cruz
# SPDX-License-Identifier: AGPL-3.0-only
# See LICENSE for the complete license text.

from __future__ import annotations

import json
import re
from typing import Any

from ..constraints import MAX_THEME_CHARACTERS, MAX_TITLE_CHARACTERS
from .base import GenerationRequest


class MockTextProvider:
    """Deterministic fixture provider used by tests and the offline demo."""

    name = "mock"
    model = "fixture-v1"

    def generate(self, request: GenerationRequest) -> str:
        if request.task == "script.generate":
            return self._generate_script(request.data)
        if request.task == "script.regionalize":
            return self._regionalize(request.data)
        raise ValueError(f"Unsupported mock task: {request.task}")

    @staticmethod
    def _generate_script(data: dict[str, Any] | Any) -> str:
        theme = _clean_theme(data.get("theme"))
        locale = str(data.get("locale", "en-US"))
        if locale not in {"en-US", "pt-BR", "es-ES"}:
            raise ValueError("The offline fixture supports en-US, pt-BR, and es-ES.")
        excerpt = _truncate_theme(theme, 75)
        script = {
            "title": _bounded_title("A quick guide to ", theme),
            "locale": locale,
            "scenes": [
                {"narration": f"Start with one clear idea about {excerpt}."},
                {"narration": "Choose one small detail and explain it simply."},
                {"narration": "End with one useful action the viewer can try."},
            ],
        }
        if locale == "pt-BR":
            script["title"] = _bounded_title("Um guia rápido sobre ", theme)
            script["scenes"] = [
                {"narration": f"Comece com uma ideia clara sobre {excerpt}."},
                {"narration": "Escolha um detalhe e explique de forma simples."},
                {"narration": "Termine com uma ação útil para a pessoa experimentar."},
            ]
        elif locale == "es-ES":
            script["title"] = _bounded_title("Una guía breve sobre ", theme)
            script["scenes"] = [
                {"narration": f"Empieza con una idea clara sobre {excerpt}."},
                {"narration": "Elige un detalle y explícalo con sencillez."},
                {"narration": "Termina con una acción útil que se pueda probar."},
            ]
        return json.dumps(script, ensure_ascii=False)

    @staticmethod
    def _regionalize(data: dict[str, Any] | Any) -> str:
        source = data.get("script")
        locale = str(data.get("target_locale", ""))
        if not isinstance(source, dict) or not isinstance(source.get("scenes"), list):
            raise ValueError("Mock localization requires a script object.")
        if locale not in {"en-US", "pt-BR", "es-ES"}:
            raise ValueError("The offline fixture supports en-US, pt-BR, and es-ES.")
        theme = _theme_from_title(str(source.get("title", "the topic")))
        localized = MockTextProvider._generate_script({"theme": theme, "locale": locale})
        return localized


def _clean_theme(value: Any) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    if not text:
        raise ValueError("Theme must not be empty.")
    if len(text) > MAX_THEME_CHARACTERS:
        raise ValueError("Theme must be at most 240 characters.")
    return text


def _theme_from_title(title: str) -> str:
    for prefix in ("A quick guide to ", "Um guia rápido sobre ", "Una guía breve sobre "):
        if title.startswith(prefix):
            return title[len(prefix):]
    return "the topic"

def _truncate_theme(theme: str, maximum: int) -> str:
    if len(theme) <= maximum:
        return theme
    excerpt = theme[:maximum].rstrip()
    if " " in excerpt:
        excerpt = excerpt.rsplit(" ", 1)[0]
    return excerpt or theme[:maximum]


def _bounded_title(prefix: str, theme: str) -> str:
    available = MAX_TITLE_CHARACTERS - len(prefix)
    if available <= 0:
        raise ValueError("Title prefix exceeds the title character limit.")
    return prefix + _truncate_theme(theme, available)
