# Copyright (C) 2026 Reneê Cruz
# SPDX-License-Identifier: AGPL-3.0-only
# See LICENSE for the complete license text.

from __future__ import annotations

import shutil
from pathlib import Path

from ..captions import CaptionCue
from ..scripts import VideoScript
from ..media.process import (
    DEFAULT_FFMPEG_TIMEOUT_SECONDS,
    run_media_process,
    validate_timeout_seconds,
)
from .base import SpeechResult


class SyntheticSpeechProvider:
    """Offline audio fixture: a tone with scene-timed captions, not speech."""

    name = "synthetic"

    def __init__(
        self,
        ffmpeg: str = "ffmpeg",
        tone_hz: int = 660,
        timeout_seconds: float | str = DEFAULT_FFMPEG_TIMEOUT_SECONDS,
    ) -> None:
        self.ffmpeg = ffmpeg
        self.tone_hz = int(tone_hz)
        self.timeout_seconds = validate_timeout_seconds(
            timeout_seconds, setting_name="FFMPEG_TIMEOUT_SECONDS"
        )

    def synthesize(self, script: VideoScript, output_dir: Path) -> SpeechResult:
        if not script.scenes:
            raise ValueError("Cannot synthesize an empty script.")
        executable = shutil.which(self.ffmpeg) or (self.ffmpeg if Path(self.ffmpeg).is_file() else None)
        if not executable:
            raise RuntimeError("FFmpeg is required for synthetic offline audio.")
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        audio_path = output_dir / "narration.wav"
        cues: list[CaptionCue] = []
        cursor = 0.0
        for scene in script.scenes:
            word_count = max(1, len(scene.narration.split()))
            scene_duration = max(2.4, min(6.0, word_count * 0.34))
            cues.append(CaptionCue(cursor, cursor + scene_duration, scene.narration))
            cursor += scene_duration
        command = [
            executable, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i",
            f"sine=frequency={self.tone_hz}:sample_rate=44100:duration={cursor:.3f}",
            "-af", "volume=0.08", "-c:a", "pcm_s16le", str(audio_path),
        ]
        completed = run_media_process(
            command,
            timeout_seconds=self.timeout_seconds,
            tool="FFmpeg",
            operation="synthetic audio generation",
        )
        if completed.returncode != 0 or not audio_path.is_file() or audio_path.stat().st_size == 0:
            raise RuntimeError("FFmpeg failed to create the synthetic audio fixture.")
        return SpeechResult(
            audio_path=audio_path,
            duration_seconds=cursor,
            cues=tuple(cues),
            provider=self.name,
            voice="synthetic-tone",
        )