# Copyright (C) 2026 Reneê Cruz
# SPDX-License-Identifier: AGPL-3.0-only
# See LICENSE for the complete license text.

from __future__ import annotations

from dataclasses import dataclass
from math import floor
from typing import Iterable


@dataclass(frozen=True)
class CaptionCue:
    start_seconds: float
    end_seconds: float
    text: str


def format_timestamp(seconds: float) -> str:
    total_ms = max(0, int(round(float(seconds) * 1000)))
    hours, remainder = divmod(total_ms, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    whole_seconds, milliseconds = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{whole_seconds:02},{milliseconds:03}"


def build_srt(cues: Iterable[CaptionCue], duration_seconds: float) -> str:
    duration = max(0.0, float(duration_seconds))
    blocks: list[str] = []
    for cue in cues:
        text = " ".join(cue.text.replace("\r", " ").replace("\n", " ").split())
        start = min(duration, max(0.0, float(cue.start_seconds)))
        end = min(duration, max(start, float(cue.end_seconds)))
        if not text or end - start < 0.02:
            continue
        index = len(blocks) + 1
        blocks.append(
            f"{index}\n{format_timestamp(start)} --> {format_timestamp(end)}\n{text}"
        )
    if not blocks:
        raise ValueError("No non-empty timed caption cues fit within the audio duration.")
    return "\n\n".join(blocks) + "\n"