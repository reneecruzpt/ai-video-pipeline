# Copyright (C) 2026 Reneê Cruz
# SPDX-License-Identifier: AGPL-3.0-only
# See LICENSE for the complete license text.

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from ai_video_pipeline.media.process import (
    MediaProcessTimeoutError,
    run_media_process,
    validate_timeout_seconds,
)
from ai_video_pipeline.media.render import FFmpegRenderer
from ai_video_pipeline.tts.edge import _probe_duration
from ai_video_pipeline.tts.synthetic import SyntheticSpeechProvider
from ai_video_pipeline.scripts import Scene, VideoScript


class MediaProcessTests(unittest.TestCase):
    def test_timeout_is_passed_to_subprocess_and_safe_diagnostic_is_preserved(self):
        timeout = subprocess.TimeoutExpired(["ffmpeg"], 0.25, stderr="private output")
        with patch("ai_video_pipeline.media.process.subprocess.run", side_effect=timeout) as run:
            with self.assertRaises(MediaProcessTimeoutError) as caught:
                run_media_process(
                    ["ffmpeg", "-version"],
                    timeout_seconds=0.25,
                    tool="FFmpeg",
                    operation="video render",
                )
        self.assertEqual(run.call_args.kwargs["timeout"], 0.25)
        self.assertIn("terminated", str(caught.exception))
        self.assertNotIn("private output", str(caught.exception))
        self.assertEqual(caught.exception.code, "media_process_timeout")

    def test_timeout_settings_are_finite_positive_and_bounded(self):
        self.assertEqual(validate_timeout_seconds("2.5", setting_name="FFMPEG_TIMEOUT_SECONDS"), 2.5)
        for invalid in (0, -1, float("inf"), "not-a-number", 3601):
            with self.subTest(value=invalid), self.assertRaises(ValueError):
                validate_timeout_seconds(invalid, setting_name="FFMPEG_TIMEOUT_SECONDS")

    def test_renderer_passes_configured_timeouts_to_ffmpeg_and_ffprobe(self):
        renderer = FFmpegRenderer(ffmpeg_timeout_seconds=4, ffprobe_timeout_seconds=5)
        with patch("ai_video_pipeline.media.render.run_media_process", return_value=SimpleNamespace(returncode=0, stdout="{}")) as run:
            renderer._run_ffmpeg(["ffmpeg"], Path.cwd(), operation="video render")
            self.assertEqual(run.call_args.kwargs["timeout_seconds"], 4.0)
            with tempfile.TemporaryDirectory() as temp:
                path = Path(temp) / "asset.mp4"
                path.write_bytes(b"fixture")
                run.return_value = SimpleNamespace(returncode=0, stdout='{"format":{"duration":"2.0"}}')
                self.assertEqual(renderer.probe_duration(path), 2.0)
                self.assertEqual(run.call_args.kwargs["timeout_seconds"], 5.0)

    def test_synthetic_tts_uses_configured_ffmpeg_timeout(self):
        speech = SyntheticSpeechProvider(ffmpeg="ffmpeg", timeout_seconds=8)
        script = VideoScript("Fixture", "en-US", (Scene("Start with one clear idea."), Scene("Finish with one useful action.")))
        with tempfile.TemporaryDirectory() as temp:
            with patch("ai_video_pipeline.tts.synthetic.shutil.which", return_value="ffmpeg"):
                with patch(
                    "ai_video_pipeline.tts.synthetic.run_media_process",
                    side_effect=MediaProcessTimeoutError("FFmpeg", "synthetic audio generation", 8),
                ) as run:
                    with self.assertRaises(MediaProcessTimeoutError):
                        speech.synthesize(script, Path(temp))
                    self.assertEqual(run.call_args.kwargs["timeout_seconds"], 8.0)

    def test_edge_ffprobe_passes_configured_timeout(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "speech.mp3"
            path.write_bytes(b"fixture")
            with patch("ai_video_pipeline.tts.edge.shutil.which", return_value="ffprobe"):
                with patch("ai_video_pipeline.tts.edge.run_media_process", return_value=SimpleNamespace(returncode=0, stdout="2.75")) as run:
                    self.assertEqual(_probe_duration(path, "ffprobe", 6.5), 2.75)
                    self.assertEqual(run.call_args.kwargs["timeout_seconds"], 6.5)

    def test_final_render_requires_expected_streams_codecs_dimensions_and_duration(self):
        valid = {
            "streams": [
                {"codec_type": "video", "codec_name": "h264", "width": 360, "height": 640},
                {"codec_type": "audio", "codec_name": "aac"},
            ],
            "format": {"duration": "8.5"},
        }
        with tempfile.TemporaryDirectory() as temp:
            video = Path(temp) / "video.mp4"
            video.write_bytes(b"nonempty fixture")
            renderer = FFmpegRenderer(width=360, height=640)
            with patch("ai_video_pipeline.media.render.run_media_process", return_value=SimpleNamespace(returncode=0, stdout=json.dumps(valid))) as run:
                self.assertEqual(renderer._verify_output(video, expected_duration=8.5), 8.5)
                self.assertIn("stream=codec_type,codec_name,width,height:format=duration", run.call_args.args[0])
            for broken in (
                {"streams": valid["streams"][:1], "format": valid["format"]},
                {"streams": [{**valid["streams"][0], "codec_name": "vp9"}, valid["streams"][1]], "format": valid["format"]},
                {"streams": [{**valid["streams"][0], "width": 720}, valid["streams"][1]], "format": valid["format"]},
                {"streams": valid["streams"], "format": {"duration": "12"}},
                {"streams": valid["streams"], "format": {"duration": "NaN"}},
            ):
                with self.subTest(probe=broken), patch(
                    "ai_video_pipeline.media.render.run_media_process",
                    return_value=SimpleNamespace(returncode=0, stdout=json.dumps(broken)),
                ), self.assertRaises(RuntimeError):
                    renderer._verify_output(video, expected_duration=8.5)

    def test_render_does_not_report_success_when_ffmpeg_leaves_no_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            audio = root / "audio.wav"
            captions = root / "captions.srt"
            audio.write_bytes(b"audio")
            captions.write_text("1\n00:00:00,000 --> 00:00:01,000\nText\n", encoding="utf-8")
            renderer = FFmpegRenderer(width=360, height=640)
            with patch("ai_video_pipeline.media.render._find_executable", return_value="ffmpeg"):
                with patch.object(renderer, "_run_ffmpeg"):
                    with self.assertRaisesRegex(RuntimeError, "non-empty video"):
                        renderer.render(
                            audio_path=audio, captions_path=captions, duration_seconds=2,
                            output_path=root / "missing.mp4",
                        )

    def test_missing_or_empty_output_is_never_successful(self):
        with tempfile.TemporaryDirectory() as temp:
            renderer = FFmpegRenderer(width=360, height=640)
            with self.assertRaisesRegex(RuntimeError, "non-empty video"):
                renderer._verify_output(Path(temp) / "missing.mp4", expected_duration=8.5)


if __name__ == "__main__":
    unittest.main()
