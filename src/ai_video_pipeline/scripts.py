# Copyright (C) 2026 Reneê Cruz
# SPDX-License-Identifier: AGPL-3.0-only
# See LICENSE for the complete license text.

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Iterable

from .constraints import MAX_THEME_CHARACTERS, MAX_TITLE_CHARACTERS
from .providers.base import GenerationRequest, TextProvider


class ScriptValidationError(ValueError):
    """Raised when generated script JSON fails local structural validation."""


@dataclass(frozen=True)
class Scene:
    narration: str


@dataclass(frozen=True)
class VideoScript:
    title: str
    locale: str
    scenes: tuple[Scene, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "locale": self.locale,
            "scenes": [{"narration": scene.narration} for scene in self.scenes],
        }

    @property
    def narration(self) -> str:
        return " ".join(scene.narration for scene in self.scenes)


def generate_script(theme: str, locale: str, provider: TextProvider) -> VideoScript:
    normalized_theme = _validate_theme(theme)
    raw = provider.generate(
        GenerationRequest(
            task="script.generate",
            data={"theme": normalized_theme, "locale": _validate_locale(locale)},
        )
    )
    return parse_script(raw, expected_locale=locale)


def regionalize_script(
    source: VideoScript,
    target_locale: str,
    provider: TextProvider,
) -> VideoScript:
    target_locale = _validate_locale(target_locale)
    if source.locale == target_locale:
        return source
    raw = provider.generate(
        GenerationRequest(
            task="script.regionalize",
            data={"script": source.as_dict(), "target_locale": target_locale},
        )
    )
    result = parse_script(raw, expected_locale=target_locale)
    if len(result.scenes) != len(source.scenes):
        raise ScriptValidationError("Regionalization must preserve the scene count.")
    return result


def parse_script(raw: str, *, expected_locale: str | None = None) -> VideoScript:
    try:
        document = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        raise ScriptValidationError("Provider output must be a single valid JSON object.") from None
    if not isinstance(document, dict) or set(document) != {"title", "locale", "scenes"}:
        raise ScriptValidationError("Script JSON must contain exactly title, locale, and scenes.")
    title = _clean_text(document.get("title"), "title", maximum=MAX_TITLE_CHARACTERS)
    locale = _validate_locale(document.get("locale"))
    if expected_locale and locale != expected_locale:
        raise ScriptValidationError("Script locale does not match the requested locale.")
    raw_scenes = document.get("scenes")
    if not isinstance(raw_scenes, list) or not 2 <= len(raw_scenes) <= 8:
        raise ScriptValidationError("A script must contain between 2 and 8 scenes.")
    scenes: list[Scene] = []
    for index, item in enumerate(raw_scenes, start=1):
        if not isinstance(item, dict) or set(item) != {"narration"}:
            raise ScriptValidationError(f"Scene {index} must contain only narration.")
        narration = _clean_text(item.get("narration"), f"scene {index} narration", maximum=320)
        word_count = len(re.findall(r"\b[\w'-]+\b", narration, flags=re.UNICODE))
        if not 3 <= word_count <= 60:
            raise ScriptValidationError(f"Scene {index} must contain 3 to 60 words.")
        scenes.append(Scene(narration=narration))
    return VideoScript(title=title, locale=locale, scenes=tuple(scenes))


def _clean_text(value: Any, label: str, *, maximum: int) -> str:
    if not isinstance(value, str):
        raise ScriptValidationError(f"{label} must be a string.")
    text = " ".join(value.split())
    if not text or len(text) > maximum or any(ord(char) < 32 for char in text):
        raise ScriptValidationError(f"{label} is empty, too long, or contains control characters.")
    return text


def _validate_theme(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("Theme must be text.")
    theme = " ".join(value.split())
    if not theme or len(theme) > MAX_THEME_CHARACTERS:
        raise ValueError("Theme must contain 1 to 240 characters.")
    return theme


def _validate_locale(value: Any) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[a-z]{2,3}(?:-[A-Z][a-z]{3})?(?:-[A-Z]{2}|-[0-9]{3})?", value):
        raise ScriptValidationError("Locale must be a BCP 47 style language tag.")
    return value