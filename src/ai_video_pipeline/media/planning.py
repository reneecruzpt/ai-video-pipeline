# Copyright (C) 2026 Reneê Cruz
# SPDX-License-Identifier: AGPL-3.0-only
# See LICENSE for the complete license text.

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence


@dataclass(frozen=True)
class EditSegment:
    source_index: int
    start_seconds: float
    duration_seconds: float
    cycle: int


def clip_timeline_duration(
    clip_durations: Sequence[float],
    *,
    fade_duration: float = 0.0,
) -> float:
    if not clip_durations:
        return 0.0
    durations = [max(0.0, float(value or 0.0)) for value in clip_durations]
    return round(
        sum(durations) - max(0.0, fade_duration) * (len(durations) - 1),
        3,
    )


def plan_round_robin_segments(
    source_durations: Sequence[float],
    target_duration: float,
    *,
    fade_duration: float = 0.0,
    first_segment_seconds: float = 6.0,
    segment_seconds: float = 6.0,
    max_segment_seconds: float = 8.0,
) -> list[EditSegment]:
    """Plan a generic round-robin timeline from available local media durations."""
    durations = [max(0.0, float(value or 0.0)) for value in source_durations]
    if not durations or target_duration <= 0:
        return []
    if min(first_segment_seconds, segment_seconds, max_segment_seconds) <= 0:
        raise ValueError("Segment durations must be positive.")
    cursors = [0.0] * len(durations)
    cycles = [0] * len(durations)
    segments: list[EditSegment] = []
    timeline = 0.0
    source_index = 0
    attempts = 0
    max_attempts = max(100, len(durations) * 100)
    while timeline + 0.001 < target_duration and attempts < max_attempts:
        attempts += 1
        if not any(cursors[index] < durations[index] - 0.001 for index in range(len(durations))):
            break
        available = durations[source_index] - cursors[source_index]
        if available <= 0.001:
            source_index = (source_index + 1) % len(durations)
            continue
        desired = first_segment_seconds if not segments else segment_seconds
        needed = target_duration - timeline + (fade_duration if segments else 0.0)
        take = min(desired, max_segment_seconds, available, needed)
        if take <= 0.05:
            source_index = (source_index + 1) % len(durations)
            continue
        segments.append(
            EditSegment(
                source_index=source_index,
                start_seconds=round(cursors[source_index], 3),
                duration_seconds=round(take, 3),
                cycle=cycles[source_index],
            )
        )
        cursors[source_index] += take
        cycles[source_index] += 1
        timeline += take if len(segments) == 1 else take - fade_duration
        source_index = (source_index + 1) % len(durations)
    return segments