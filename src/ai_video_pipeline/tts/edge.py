# Copyright (C) 2026 Reneê Cruz
# SPDX-License-Identifier: AGPL-3.0-only
# See LICENSE for the complete license text.

from __future__ import annotations

import asyncio
import json
import os
import shutil
from pathlib import Path
from typing import Any, Iterable, Mapping

from ..captions import CaptionCue
from ..media.process import (
    DEFAULT_FFPROBE_TIMEOUT_SECONDS,
    run_media_process,
    validate_timeout_seconds,
)
from ..scripts import VideoScript
from .base import SpeechResult


DEFAULT_VOICES = {
    "en-US": "en-US-AriaNeural",
    "pt-BR": "pt-BR-FranciscaNeural",
    "es-ES": "es-ES-ElviraNeural",
}
TICKS_PER_SECOND = 10_000_000


class EdgeTTSProvider:
    """Optional online TTS adapter using streamed word-boundary events."""

    name = "edge-tts"

    def __init__(
        self,
        *,
        voices: Mapping[str, str] | None = None,
        ffprobe: str = "ffprobe",
        ffprobe_timeout_seconds: float | str = DEFAULT_FFPROBE_TIMEOUT_SECONDS,
        voice_environment: Mapping[str, str] | None = None,
    ) -> None:
        self.voices = dict(DEFAULT_VOICES)
        self.voices.update(voices or {})
        values = os.environ if voice_environment is None else voice_environment
        raw = values.get("EDGE_TTS_VOICES_JSON", "")
        if raw:
            try:
                configured = json.loads(raw)
            except json.JSONDecodeError:
                raise ValueError("EDGE_TTS_VOICES_JSON must contain a JSON object.") from None
            if not isinstance(configured, dict) or any(
                not isinstance(key, str) or not isinstance(value, str) or not value.strip()
                for key, value in configured.items()
            ):
                raise ValueError("EDGE_TTS_VOICES_JSON must map locale strings to voice strings.")
            self.voices.update(configured)
        self.ffprobe = ffprobe
        self.ffprobe_timeout_seconds = validate_timeout_seconds(
            ffprobe_timeout_seconds, setting_name="FFPROBE_TIMEOUT_SECONDS"
        )

    def synthesize(self, script: VideoScript, output_dir: Path) -> SpeechResult:
        try:
            import edge_tts
        except ImportError:
            raise RuntimeError("Install the optional dependency with: pip install .[edge-tts]") from None
        voice = self.voices.get(script.locale)
        if not voice:
            raise ValueError(f"No Edge TTS voice is configured for locale {script.locale}.")
        text = " ".join(scene.narration for scene in script.scenes)
        if not text.strip():
            raise ValueError("Cannot synthesize an empty script.")
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        audio_path = output_dir / "narration.mp3"
        boundaries = asyncio.run(_stream_audio_and_boundaries(edge_tts, text, voice, audio_path))
        if not boundaries or not audio_path.is_file() or audio_path.stat().st_size == 0:
            raise RuntimeError("Edge TTS returned no complete audio or word-boundary events.")
        duration = _probe_duration(audio_path, self.ffprobe, self.ffprobe_timeout_seconds)
        cues = group_word_boundaries(boundaries, duration)
        if not cues:
            raise RuntimeError("Edge TTS returned boundaries that could not form timed captions.")
        return SpeechResult(
            audio_path=audio_path,
            duration_seconds=duration,
            cues=tuple(cues),
            provider=self.name,
            voice=voice,
        )


async def _stream_audio_and_boundaries(
    edge_tts_module: Any,
    text: str,
    voice: str,
    audio_path: Path,
) -> list[dict[str, Any]]:
    communicate = edge_tts_module.Communicate(text, voice, boundary="WordBoundary")
    boundaries: list[dict[str, Any]] = []
    with audio_path.open("wb") as audio_file:
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio":
                audio_file.write(chunk.get("data", b""))
            elif chunk.get("type") == "WordBoundary":
                boundaries.append({
                    "text": str(chunk.get("text", "")),
                    "offset": float(chunk.get("offset", 0)),
                    "duration": float(chunk.get("duration", 0)),
                })
    return boundaries


def group_word_boundaries(
    boundaries: Iterable[Mapping[str, Any]],
    audio_duration: float,
    *,
    max_words: int = 5,
    max_characters: int = 42,
) -> list[CaptionCue]:
    grouped: list[CaptionCue] = []
    words: list[str] = []
    start: float | None = None
    end = 0.0

    def flush() -> None:
        nonlocal words, start, end
        if words and start is not None and end > start:
            grouped.append(CaptionCue(start, min(audio_duration, end), " ".join(words)))
        words = []
        start = None
        end = 0.0

    for boundary in boundaries:
        text = " ".join(str(boundary.get("text", "")).split())
        try:
            word_start = float(boundary.get("offset", 0)) / TICKS_PER_SECOND
            word_end = word_start + float(boundary.get("duration", 0)) / TICKS_PER_SECOND
        except (TypeError, ValueError):
            continue
        word_start = max(0.0, min(audio_duration, word_start))
        word_end = max(word_start, min(audio_duration, word_end))
        if not text or word_end - word_start < 0.005:
            continue
        if words and (
            len(words) >= max_words
            or len(" ".join([*words, text])) > max_characters
            or word_start - end > 0.7
        ):
            flush()
        if start is None:
            start = word_start
        words.append(text)
        end = max(end, word_end)
    flush()
    return grouped


def _probe_duration(
    path: Path,
    ffprobe: str,
    timeout_seconds: float = DEFAULT_FFPROBE_TIMEOUT_SECONDS,
) -> float:
    executable = shutil.which(ffprobe) or (ffprobe if Path(ffprobe).is_file() else None)
    if not executable:
        raise RuntimeError("ffprobe is required to time Edge TTS audio.")
    completed = run_media_process(
        [
            executable, "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(path),
        ],
        timeout_seconds=timeout_seconds,
        tool="ffprobe",
        operation="Edge TTS audio duration probe",
    )
    if completed.returncode != 0:
        raise RuntimeError("ffprobe could not read the TTS audio duration.")
    try:
        duration = float(completed.stdout.strip())
    except ValueError:
        raise RuntimeError("ffprobe returned an invalid TTS duration.") from None
    if duration <= 0:
        raise RuntimeError("TTS audio duration must be positive.")
    return duration