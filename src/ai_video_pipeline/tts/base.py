# Copyright (C) 2026 Reneê Cruz
# SPDX-License-Identifier: AGPL-3.0-only
# See LICENSE for the complete license text.

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, Sequence

from ..captions import CaptionCue
from ..scripts import VideoScript


@dataclass(frozen=True)
class SpeechResult:
    audio_path: Path
    duration_seconds: float
    cues: tuple[CaptionCue, ...]
    provider: str
    voice: str


class SpeechProvider(Protocol):
    name: str

    def synthesize(self, script: VideoScript, output_dir: Path) -> SpeechResult:
        ...