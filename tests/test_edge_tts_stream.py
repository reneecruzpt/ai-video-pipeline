# Copyright (C) 2026 Reneê Cruz
# SPDX-License-Identifier: AGPL-3.0-only
# See LICENSE for the complete license text.

import asyncio
import tempfile
import unittest
from pathlib import Path

from ai_video_pipeline.tts.edge import _stream_audio_and_boundaries


class FakeCommunicate:
    def __init__(self, text, voice, *, boundary):
        self.boundary = boundary

    async def stream(self):
        yield {"type": "audio", "data": b"mp3-fixture"}
        yield {"type": "WordBoundary", "text": "Hello", "offset": 0, "duration": 10000000}


class FakeEdgeTTS:
    Communicate = FakeCommunicate


class EdgeStreamTests(unittest.TestCase):
    def test_stream_captures_audio_and_boundary_without_network(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "audio.mp3"
            result = asyncio.run(_stream_audio_and_boundaries(FakeEdgeTTS, "Hello", "en-US-Test", path))
            self.assertEqual(path.read_bytes(), b"mp3-fixture")
            self.assertEqual(result[0]["text"], "Hello")
            self.assertEqual(result[0]["duration"], 10000000)


if __name__ == "__main__":
    unittest.main()