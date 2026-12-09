# Copyright (C) 2026 Reneê Cruz
# SPDX-License-Identifier: AGPL-3.0-only
# See LICENSE for the complete license text.

import json
import unittest

from ai_video_pipeline.providers.mock import MockTextProvider
from ai_video_pipeline.scripts import (
    ScriptValidationError,
    generate_script,
    parse_script,
    regionalize_script,
)


class ScriptTests(unittest.TestCase):
    def test_mock_generates_and_localizes_valid_script(self):
        provider = MockTextProvider()
        source = generate_script("urban gardens", "en-US", provider)
        localized = regionalize_script(source, "pt-BR", provider)
        self.assertEqual(len(source.scenes), 3)
        self.assertEqual(localized.locale, "pt-BR")
        self.assertIn("Comece", localized.scenes[0].narration)

    def test_rejects_wrong_keys_and_wrong_locale(self):
        with self.assertRaises(ScriptValidationError):
            parse_script('{"title":"x","locale":"en-US","scenes":[],"prompt":"private"}')
        document = {
            "title": "A concise guide",
            "locale": "pt-BR",
            "scenes": [
                {"narration": "Comece com uma ideia simples."},
                {"narration": "Termine com um passo prático."},
            ],
        }
        with self.assertRaises(ScriptValidationError):
            parse_script(json.dumps(document), expected_locale="en-US")

    def test_rejects_too_few_scenes_and_short_narration(self):
        with self.assertRaises(ScriptValidationError):
            parse_script('{"title":"x","locale":"en-US","scenes":[{"narration":"Too short"}]}')

    def test_rejects_empty_or_overlong_theme(self):
        provider = MockTextProvider()
        with self.assertRaises(ValueError):
            generate_script("  ", "en-US", provider)
        with self.assertRaises(ValueError):
            generate_script("x" * 241, "en-US", provider)

    def test_theme_boundaries_do_not_break_mock_title_limit(self):
        provider = MockTextProvider()
        for length in (100, 240):
            with self.subTest(theme_length=length):
                script = generate_script("x" * length, "en-US", provider)
                self.assertLessEqual(len(script.title), 100)
                self.assertLessEqual(len(script.scenes[0].narration), 320)
        self.assertEqual(len(generate_script("x" * 100, "en-US", provider).title), 100)

    def test_title_boundary_is_consistent_with_validator(self):
        body = {"locale": "en-US", "scenes": [
            {"narration": "Start with one clear idea."},
            {"narration": "Finish with one useful next step."},
        ]}
        body["title"] = "t" * 100
        self.assertEqual(len(parse_script(json.dumps(body)).title), 100)
        body["title"] = "t" * 101
        with self.assertRaises(ScriptValidationError):
            parse_script(json.dumps(body))


if __name__ == "__main__":
    unittest.main()