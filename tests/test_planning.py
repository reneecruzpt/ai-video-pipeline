# Copyright (C) 2026 Reneê Cruz
# SPDX-License-Identifier: AGPL-3.0-only
# See LICENSE for the complete license text.

import unittest

from ai_video_pipeline.media.planning import clip_timeline_duration, plan_round_robin_segments


class EditPlanningTests(unittest.TestCase):
    def test_round_robin_segments_cover_target_from_two_sources(self):
        segments = plan_round_robin_segments([9, 9], 12, segment_seconds=6, max_segment_seconds=6)
        self.assertEqual([item.source_index for item in segments], [0, 1])
        self.assertEqual(clip_timeline_duration([item.duration_seconds for item in segments]), 12)

    def test_empty_or_insufficient_sources_are_reported_by_duration(self):
        self.assertEqual(plan_round_robin_segments([], 5), [])
        segments = plan_round_robin_segments([2], 5, segment_seconds=2, max_segment_seconds=2)
        self.assertEqual(clip_timeline_duration([s.duration_seconds for s in segments]), 2)


if __name__ == "__main__":
    unittest.main()