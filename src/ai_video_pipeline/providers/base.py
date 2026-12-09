# Copyright (C) 2026 Reneê Cruz
# SPDX-License-Identifier: AGPL-3.0-only
# See LICENSE for the complete license text.

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal, Mapping, Protocol, runtime_checkable


TaskName = Literal["script.generate", "script.regionalize"]


@dataclass(frozen=True)
class GenerationRequest:
    task: TaskName
    data: Mapping[str, Any]


@runtime_checkable
class TextProvider(Protocol):
    name: str
    model: str

    def generate(self, request: GenerationRequest) -> str:
        """Return JSON text for the requested pipeline task."""
        ...
