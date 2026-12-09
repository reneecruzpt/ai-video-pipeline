# Copyright (C) 2026 Reneê Cruz
# SPDX-License-Identifier: AGPL-3.0-only
# See LICENSE for the complete license text.

from __future__ import annotations

import json
import math
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

from .assets import VisualAsset
from .planning import clip_timeline_duration, plan_round_robin_segments
from .process import (
    DEFAULT_FFMPEG_TIMEOUT_SECONDS,
    DEFAULT_FFPROBE_TIMEOUT_SECONDS,
    run_media_process,
    validate_timeout_seconds,
)


@dataclass(frozen=True)
class RenderResult:
    video_path: Path
    duration_seconds: float
    visual_segments: tuple[dict[str, Any], ...]


class FFmpegRenderer:
    """CPU FFmpeg renderer with bounded subprocess time and verified output streams."""

    def __init__(
        self,
        *,
        ffmpeg: str = "ffmpeg",
        ffprobe: str = "ffprobe",
        width: int = 720,
        height: int = 1280,
        fps: int = 25,
        ffmpeg_timeout_seconds: float | str = DEFAULT_FFMPEG_TIMEOUT_SECONDS,
        ffprobe_timeout_seconds: float | str = DEFAULT_FFPROBE_TIMEOUT_SECONDS,
    ) -> None:
        self.ffmpeg = ffmpeg
        self.ffprobe = ffprobe
        self.width = width
        self.height = height
        self.fps = fps
        self.ffmpeg_timeout_seconds = validate_timeout_seconds(
            ffmpeg_timeout_seconds, setting_name="FFMPEG_TIMEOUT_SECONDS"
        )
        self.ffprobe_timeout_seconds = validate_timeout_seconds(
            ffprobe_timeout_seconds, setting_name="FFPROBE_TIMEOUT_SECONDS"
        )

    def probe_duration(self, path: Path) -> float:
        payload = self._probe_json(
            path,
            "format=duration",
            operation="duration probe",
        )
        try:
            duration = float(payload["format"]["duration"])
        except (ValueError, KeyError, TypeError):
            raise RuntimeError("ffprobe returned an invalid media duration.") from None
        if not math.isfinite(duration) or duration <= 0:
            raise RuntimeError("Media duration must be finite and positive.")
        return duration

    def render(
        self,
        *,
        audio_path: Path,
        captions_path: Path,
        duration_seconds: float,
        output_path: Path,
        visuals: Sequence[VisualAsset] = (),
    ) -> RenderResult:
        duration = float(duration_seconds)
        if not math.isfinite(duration) or duration <= 0:
            raise ValueError("Render duration must be finite and positive.")
        audio_path = Path(audio_path).resolve(strict=True)
        captions_path = Path(captions_path).resolve(strict=True)
        output_path = Path(output_path).resolve()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        executable = _find_executable(self.ffmpeg)
        if not visuals:
            command = [
                executable, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                "-f", "lavfi", "-i",
                f"testsrc2=size={self.width}x{self.height}:rate={self.fps}:duration={duration:.3f}",
                "-i", str(audio_path),
                "-vf", "subtitles=captions.srt,format=yuv420p",
                "-map", "0:v:0", "-map", "1:a:0", "-t", f"{duration:.3f}",
                "-c:v", "libx264", "-preset", "medium", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart",
                str(output_path),
            ]
            self._run_ffmpeg(command, captions_path.parent, operation="video render")
            verified_duration = self._verify_output(output_path, expected_duration=duration)
            return RenderResult(output_path, verified_duration, ())

        durations = [
            duration if asset.media_type == "image" else self.probe_duration(asset.path)
            for asset in visuals
        ]
        segments = plan_round_robin_segments(
            durations,
            duration,
            fade_duration=0.0,
            first_segment_seconds=6.0,
            segment_seconds=6.0,
            max_segment_seconds=8.0,
        )
        planned_duration = clip_timeline_duration(
            [segment.duration_seconds for segment in segments],
            fade_duration=0.0,
        )
        if planned_duration + 0.05 < duration:
            raise RuntimeError(
                "Approved local videos do not contain enough total duration for this soundtrack. "
                "Add longer footage or use an image asset."
            )

        command = [executable, "-nostdin", "-hide_banner", "-loglevel", "error", "-y"]
        for segment in segments:
            asset = visuals[segment.source_index]
            if asset.media_type == "image":
                command.extend([
                    "-loop", "1", "-framerate", str(self.fps),
                    "-t", f"{segment.duration_seconds:.3f}", "-i", str(asset.path),
                ])
            else:
                command.extend([
                    "-ss", f"{segment.start_seconds:.3f}",
                    "-t", f"{segment.duration_seconds:.3f}", "-i", str(asset.path),
                ])
        audio_index = len(segments)
        command.extend(["-i", str(audio_path)])
        filters: list[str] = []
        input_labels: list[str] = []
        for index, segment in enumerate(segments):
            label = f"v{index}"
            filters.append(
                f"[{index}:v:0]scale={self.width}:{self.height}:"
                "force_original_aspect_ratio=increase,"
                f"crop={self.width}:{self.height},setsar=1,"
                f"trim=duration={segment.duration_seconds:.3f},"
                f"setpts=PTS-STARTPTS[{label}]"
            )
            input_labels.append(f"[{label}]")
        filters.append(
            "".join(input_labels)
            + f"concat=n={len(segments)}:v=1:a=0,"
            + "subtitles=captions.srt,format=yuv420p[vout]"
        )
        command.extend([
            "-filter_complex", ";".join(filters),
            "-map", "[vout]", "-map", f"{audio_index}:a:0",
            "-t", f"{duration:.3f}",
            "-c:v", "libx264", "-preset", "medium", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart",
            str(output_path),
        ])
        self._run_ffmpeg(command, captions_path.parent, operation="video render")
        verified_duration = self._verify_output(output_path, expected_duration=duration)
        provenance = tuple(
            {
                "asset_id": visuals[segment.source_index].asset_id,
                "sha256": visuals[segment.source_index].sha256,
                "license": visuals[segment.source_index].license,
                "source": visuals[segment.source_index].source,
                "creator": visuals[segment.source_index].creator,
                "start_seconds": segment.start_seconds,
                "duration_seconds": segment.duration_seconds,
            }
            for segment in segments
        )
        return RenderResult(output_path, verified_duration, provenance)

    def _run_ffmpeg(self, command: list[str], cwd: Path, *, operation: str) -> None:
        completed = run_media_process(
            command,
            cwd=cwd,
            timeout_seconds=self.ffmpeg_timeout_seconds,
            tool="FFmpeg",
            operation=operation,
        )
        if completed.returncode != 0:
            raise RuntimeError(
                f"FFmpeg failed during {operation} with exit status {completed.returncode}; "
                "diagnostic output was not logged."
            )

    def _probe_json(self, path: Path, entries: str, *, operation: str) -> dict[str, Any]:
        executable = _find_executable(self.ffprobe)
        completed = run_media_process(
            [
                executable, "-v", "error", "-show_entries", entries,
                "-of", "json", str(path),
            ],
            timeout_seconds=self.ffprobe_timeout_seconds,
            tool="ffprobe",
            operation=operation,
        )
        if completed.returncode != 0:
            raise RuntimeError(
                f"ffprobe failed during {operation} with exit status {completed.returncode}; "
                "diagnostic output was not logged."
            )
        try:
            payload = json.loads(completed.stdout)
        except (json.JSONDecodeError, TypeError):
            raise RuntimeError(f"ffprobe returned invalid data during {operation}.") from None
        if not isinstance(payload, dict):
            raise RuntimeError(f"ffprobe returned invalid data during {operation}.")
        return payload

    def _verify_output(self, path: Path, *, expected_duration: float) -> float:
        if not path.is_file() or path.stat().st_size == 0:
            raise RuntimeError("FFmpeg did not create a non-empty video.")
        payload = self._probe_json(
            path,
            "stream=codec_type,codec_name,width,height:format=duration",
            operation="final render validation",
        )
        streams = payload.get("streams")
        if not isinstance(streams, list):
            raise RuntimeError("Rendered video is missing probeable media streams.")
        videos = [item for item in streams if isinstance(item, dict) and item.get("codec_type") == "video"]
        audios = [item for item in streams if isinstance(item, dict) and item.get("codec_type") == "audio"]
        if not videos or not audios:
            raise RuntimeError("Rendered video must contain both video and audio streams.")
        video = videos[0]
        audio = audios[0]
        if video.get("codec_name") != "h264" or audio.get("codec_name") != "aac":
            raise RuntimeError("Rendered video must contain H.264 video and AAC audio streams.")
        if video.get("width") != self.width or video.get("height") != self.height:
            raise RuntimeError(
                f"Rendered video dimensions must be {self.width}x{self.height}."
            )
        try:
            actual_duration = float(payload["format"]["duration"])
        except (KeyError, TypeError, ValueError):
            raise RuntimeError("Rendered video has no valid container duration.") from None
        tolerance = max(0.5, min(1.0, expected_duration * 0.05))
        if not math.isfinite(actual_duration) or actual_duration <= 0 or abs(actual_duration - expected_duration) > tolerance:
            raise RuntimeError(
                f"Rendered duration {actual_duration:g}s is outside the {tolerance:g}s "
                f"tolerance for requested duration {expected_duration:g}s."
            )
        return actual_duration


def _find_executable(name: str) -> str:
    resolved = shutil.which(name)
    if resolved:
        return resolved
    if Path(name).is_file():
        return str(Path(name).resolve())
    raise RuntimeError(f"Required media executable was not found: {Path(name).name}")

