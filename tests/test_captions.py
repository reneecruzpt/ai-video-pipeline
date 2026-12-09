# Copyright (C) 2026 Reneê Cruz
# SPDX-License-Identifier: AGPL-3.0-only
# See LICENSE for the complete license text.

import unittest

from ai_video_pipeline.captions import CaptionCue, build_srt, format_timestamp
from ai_video_pipeline.tts.edge import TICKS_PER_SECOND, group_word_boundaries


class CaptionTests(unittest.TestCase):
    def test_srt_clips_cues_to_audio_duration(self):
        result = build_srt(
            [CaptionCue(0, 3.2, "Hello world"), CaptionCue(3.2, 4.0, "End")],
            3.5,
        )
        self.assertIn("00:00:00,000 --> 00:00:03,200", result)
        self.assertIn("00:00:03,200 --> 00:00:03,500", result)

    def test_timestamp_rounding(self):
        self.assertEqual(format_timestamp(61.2346), "00:01:01,235")

    def test_word_boundaries_are_grouped_using_real_offsets(self):
        events = [
            {"text": "One", "offset": 0, "duration": 2_500_000},
            {"text": "clear", "offset": 2_600_000, "duration": 3_000_000},
            {"text": "idea.", "offset": 5_700_000, "duration": 4_000_000},
        ]
        cues = group_word_boundaries(events, 2.0, max_words=2)
        self.assertEqual(len(cues), 2)
        self.assertAlmostEqual(cues[0].start_seconds, 0)
        self.assertAlmostEqual(cues[0].end_seconds, 0.56)
        self.assertEqual(cues[1].text, "idea.")
        self.assertAlmostEqual(cues[1].start_seconds, 0.57)
        self.assertAlmostEqual(cues[1].end_seconds, 0.97)


if __name__ == "__main__":
    unittest.main()


