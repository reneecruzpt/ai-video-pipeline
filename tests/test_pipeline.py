# Copyright (C) 2026 Reneê Cruz
# SPDX-License-Identifier: AGPL-3.0-only
# See LICENSE for the complete license text.

import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from ai_video_pipeline.media.assets import load_approved_assets
from ai_video_pipeline.media.render import FFmpegRenderer
from ai_video_pipeline.captions import CaptionCue
from ai_video_pipeline.media.process import MediaProcessTimeoutError
from ai_video_pipeline.pipeline import run_pipeline
from ai_video_pipeline.providers.mock import MockTextProvider
from ai_video_pipeline.scripts import Scene, VideoScript
from ai_video_pipeline.tts.base import SpeechResult
from ai_video_pipeline.tts.synthetic import SyntheticSpeechProvider


FFMPEG_AVAILABLE = shutil.which("ffmpeg") is not None
FFPROBE_AVAILABLE = shutil.which("ffprobe") is not None


@unittest.skipUnless(FFMPEG_AVAILABLE and FFPROBE_AVAILABLE, "FFmpeg and ffprobe are required for media integration tests")
class PipelineIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.renderer = FFmpegRenderer(width=360, height=640, fps=12)
        self.speech = SyntheticSpeechProvider()

    def tearDown(self):
        self.temp.cleanup()

    def test_full_offline_path_generates_localized_videos_and_manifest(self):
        run_root = run_pipeline(
            theme="community gardens",
            output_dir=self.root / "runs",
            provider=MockTextProvider(),
            speech_provider=self.speech,
            renderer=self.renderer,
            locales=("en-US", "pt-BR"),
            run_id="offline-test",
        )
        manifest = json.loads((run_root / "run_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["ai_provider"]["name"], "mock")
        self.assertEqual(
            [task["task"] for task in manifest["ai_provider"]["tasks"]],
            ["script.generate", "script.regionalize"],
        )
        self.assertNotIn("community gardens", json.dumps(manifest))
        self.assertFalse(manifest["input"]["theme_text_in_manifest"])
        self.assertFalse(manifest["input"]["theme_sha256_is_anonymization"])
        self.assertTrue(manifest["input"]["generated_artifacts_may_contain_theme"])
        self.assertNotIn("theme_text_stored", manifest["input"])
        self.assertEqual(len(manifest["outputs"]), 2)
        for locale in ("en-US", "pt-BR"):
            self.assertTrue((run_root / locale / "video.mp4").is_file())
            self.assertTrue((run_root / locale / "captions.srt").is_file())
            self.assertTrue((run_root / locale / "narration.wav").is_file())
        for record in manifest["outputs"]:
            video_record = record["video_file"]
            self.assertEqual(len(video_record["sha256"]), 64)
            self.assertEqual(record["visual_source"], "synthetic-test-pattern")
            self.assertEqual(record["tts"]["provider"], "synthetic")

    def test_local_visual_requires_rights_metadata_and_is_rendered(self):
        assets_dir = self.root / "visuals"
        assets_dir.mkdir()
        image_path = assets_dir / "fixture.png"
        subprocess.run(
            [
                shutil.which("ffmpeg"), "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                "-f", "lavfi", "-i", "color=c=navy:s=360x640",
                "-frames:v", "1", str(image_path),
            ],
            check=True,
            capture_output=True,
            shell=False,
        )
        digest = hashlib.sha256(image_path.read_bytes()).hexdigest()
        manifest = {
            "assets": [{
                "id": "test-visual",
                "path": "fixture.png",
                "media_type": "image",
                "status": "approved",
                "source": "synthetic test fixture",
                "creator": "test suite",
                "license": "CC0 test-only fixture",
                "sha256": digest,
                "tags": ["abstract"],
            }]
        }
        (assets_dir / "assets.json").write_text(json.dumps(manifest), encoding="utf-8")
        visuals = load_approved_assets(assets_dir)
        run_root = run_pipeline(
            theme="safe local visuals",
            output_dir=self.root / "runs",
            provider=MockTextProvider(),
            speech_provider=self.speech,
            renderer=self.renderer,
            locales=("en-US",),
            visuals=visuals,
            run_id="local-asset-test",
        )
        result = json.loads((run_root / "run_manifest.json").read_text(encoding="utf-8"))
        self.assertTrue((run_root / "en-US" / "video.mp4").is_file())
        self.assertEqual(result["outputs"][0]["visual_source"], "approved-local")
        self.assertEqual(result["visual_assets"][0]["sha256"], digest)
        self.assertTrue(result["outputs"][0]["visual_segments"])


if __name__ == "__main__":
    unittest.main()

class PipelineLimitsAndFailureTests(unittest.TestCase):
    def test_locale_limit_is_checked_before_provider_or_output_side_effects(self):
        class CountingProvider(MockTextProvider):
            def __init__(self):
                self.calls = 0

            def generate(self, request):
                self.calls += 1
                return super().generate(request)

        with tempfile.TemporaryDirectory() as temp:
            provider = CountingProvider()
            output = Path(temp) / "runs"
            with self.assertRaisesRegex(ValueError, "at most 2 distinct locales"):
                run_pipeline(
                    theme="topic", output_dir=output, provider=provider,
                    speech_provider=object(), renderer=object(),
                    locales=("en-US", "pt-BR", "es-ES"), max_locales=2,
                )
            self.assertEqual(provider.calls, 0)
            self.assertFalse(output.exists())

    def test_xai_call_budget_is_preflighted_before_run(self):
        class LimitedProvider:
            name = "xai"
            model = "fixture"
            max_calls_per_run = 2
            calls = 0
            begun = False

            def generate(self, request):
                self.calls += 1
                raise AssertionError("preflight should stop before a provider call")

            def begin_run(self):
                self.begun = True

        with tempfile.TemporaryDirectory() as temp:
            provider = LimitedProvider()
            with self.assertRaisesRegex(ValueError, "needs 3 xAI requests"):
                run_pipeline(
                    theme="topic", output_dir=Path(temp) / "runs", provider=provider,
                    speech_provider=object(), renderer=object(),
                    locales=("en-US", "pt-BR", "es-ES"),
                )
            self.assertEqual(provider.calls, 0)
            self.assertFalse(provider.begun)

    def test_failure_manifest_keeps_only_safe_timeout_diagnostic(self):
        class FixedSpeech:
            name = "fixture"

            def synthesize(self, script, output_dir):
                output_dir.mkdir(parents=True, exist_ok=True)
                audio = output_dir / "audio.wav"
                audio.write_bytes(b"fixture")
                return SpeechResult(audio, 2.0, (CaptionCue(0.0, 1.5, "A safe diagnostic test."),), self.name, "fixture")

        class TimedOutRenderer:
            def render(self, **kwargs):
                raise MediaProcessTimeoutError("FFmpeg", "video render", 1.25)

        with tempfile.TemporaryDirectory() as temp:
            run_root = Path(temp) / "runs" / "timeout-test"
            with self.assertRaises(MediaProcessTimeoutError):
                run_pipeline(
                    theme="a private topic", output_dir=Path(temp) / "runs",
                    provider=MockTextProvider(), speech_provider=FixedSpeech(),
                    renderer=TimedOutRenderer(), locales=("en-US",), run_id="timeout-test",
                )
            manifest = json.loads((run_root / "run_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["error_type"], "MediaProcessTimeoutError")
            self.assertIn("FFmpeg timed out during video render after 1.25 seconds", manifest["safe_diagnostic"])
            self.assertNotIn("a private topic", json.dumps(manifest))
            self.assertFalse(manifest["input"]["theme_text_in_manifest"])
            self.assertFalse(manifest["input"]["theme_sha256_is_anonymization"])
            self.assertTrue(manifest["input"]["generated_artifacts_may_contain_theme"])
            self.assertNotIn("secret", json.dumps(manifest).lower())


