# Copyright (C) 2026 Reneê Cruz
# SPDX-License-Identifier: AGPL-3.0-only
# See LICENSE for the complete license text.

import json
import unittest
from unittest.mock import patch

from ai_video_pipeline.providers.base import GenerationRequest, TextProvider
from ai_video_pipeline.providers.mock import MockTextProvider
from ai_video_pipeline.providers.xai_provider import XAITextProvider, create_text_provider


class FakeClient:
    model = "grok-test-model"

    def __init__(self):
        self.prompts = []

    def generate(self, prompt):
        self.prompts.append(prompt)
        return '{"title":"A short guide","locale":"en-US","scenes":[{"narration":"Start with one clear idea."},{"narration":"Finish with one useful next step."}]}'


class ProviderIntegrationTests(unittest.TestCase):
    def test_xai_adapter_implements_pipeline_provider_and_routes_generation_task(self):
        client = FakeClient()
        provider = XAITextProvider(client)
        self.assertIsInstance(provider, TextProvider)
        request = GenerationRequest("script.generate", {"theme": "home gardens", "locale": "en-US"})
        output = provider.generate(request)
        self.assertIn('Task data JSON:', client.prompts[0])
        self.assertIn("script.generate", client.prompts[0])
        self.assertIn("home gardens", client.prompts[0])
        self.assertIn('"scenes"', output)
        self.assertEqual(provider.model, "grok-test-model")

    def test_xai_adapter_routes_localization_task_through_same_provider(self):
        client = FakeClient()
        provider = XAITextProvider(client)
        request = GenerationRequest(
            "script.regionalize",
            {"target_locale": "pt-BR", "script": {"title": "Short guide", "locale": "en-US", "scenes": []}},
        )
        provider.generate(request)
        self.assertIn("script.regionalize", client.prompts[0])
        self.assertIn("pt-BR", client.prompts[0])

    def test_mock_and_xai_are_selectable_through_the_factory(self):
        self.assertIsInstance(create_text_provider("mock"), MockTextProvider)
        with patch(
            "ai_video_pipeline.providers.xai_provider.XAITextProvider.from_environment",
            return_value=FakeClient(),
        ):
            self.assertIsInstance(create_text_provider("xai"), FakeClient)


if __name__ == "__main__":
    unittest.main()


