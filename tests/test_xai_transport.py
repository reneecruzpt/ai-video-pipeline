# Copyright (C) 2026 Reneê Cruz
# SPDX-License-Identifier: AGPL-3.0-only
# See LICENSE for the complete license text.

import io
import json
import unittest
from email.message import Message
from urllib.error import HTTPError

from ai_video_pipeline.providers.xai import DEFAULT_MODEL, GrokResponsesClient, ProviderError, RESPONSES_URL
from ai_video_pipeline.providers.base import GenerationRequest
from ai_video_pipeline.providers.xai_provider import XAITextProvider


class FakeResponse:
    status = 200

    def __init__(self, value):
        self._stream = io.BytesIO(json.dumps(value).encode("utf-8"))

    def read(self):
        return self._stream.read()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class XAITransportTests(unittest.TestCase):
    def test_provider_task_uses_official_responses_transport_and_store_false(self):
        captured = {}

        def opener(request, timeout):
            captured["url"] = request.full_url
            captured["headers"] = dict(request.header_items())
            captured["body"] = json.loads(request.data)
            captured["timeout"] = timeout
            return FakeResponse({
                "status": "completed",
                "output": [{"type": "message", "content": [{"type": "output_text", "text": '{"title":"A useful guide","locale":"en-US","scenes":[{"narration":"Start with one clear idea."},{"narration":"Finish with a useful step."}]}'}]}],
            })

        client = GrokResponsesClient("fixture-key", opener=opener)
        provider = XAITextProvider(client)
        response = provider.generate(GenerationRequest("script.generate", {"theme": "gardens", "locale": "en-US"}))
        self.assertEqual(captured["url"], RESPONSES_URL)
        self.assertEqual(captured["headers"]["Authorization"], "Bearer fixture-key")
        self.assertEqual(captured["body"]["model"], DEFAULT_MODEL)
        self.assertFalse(captured["body"]["store"])
        self.assertEqual(captured["body"]["max_output_tokens"], 1200)
        self.assertIn("script.generate", captured["body"]["input"])
        self.assertIn('"title"', response)

    def test_retries_explicit_429_once_and_caps_retry_after(self):
        calls = []
        delays = []
        headers = Message()
        headers["Retry-After"] = "10"

        def opener(request, timeout):
            calls.append(1)
            if len(calls) == 1:
                raise HTTPError(request.full_url, 429, "rate limited", headers, io.BytesIO(b"private"))
            return FakeResponse({
                "status": "completed",
                "output": [{"type": "message", "content": [{"type": "output_text", "text": "ok"}]}],
            })

        client = GrokResponsesClient("fixture-key", opener=opener, sleeper=delays.append)
        self.assertEqual(client.generate("fixture request"), "ok")
        self.assertEqual(len(calls), 2)
        self.assertEqual(delays, [2.0])

    def test_provider_errors_do_not_expose_response_body(self):
        headers = Message()

        def opener(request, timeout):
            raise HTTPError(request.full_url, 500, "server error", headers, io.BytesIO(b"secret response body"))

        client = GrokResponsesClient("fixture-key", opener=opener)
        with self.assertRaises(ProviderError) as caught:
            client.generate("fixture request")
        self.assertNotIn("secret response body", str(caught.exception))

    def test_output_and_per_run_request_limits_are_configurable_and_enforced(self):
        calls = []
        client = GrokResponsesClient(
            "fixture-key",
            opener=lambda request, timeout: (calls.append(request.data) or FakeResponse({
                "status": "completed",
                "output": [{"type": "message", "content": [{"type": "output_text", "text": "ok"}]}],
            })),
            max_output_tokens=640,
            max_requests_per_run=2,
        )
        provider = XAITextProvider(client)
        self.assertEqual(provider.max_calls_per_run, 2)
        provider.begin_run()
        self.assertEqual(client.generate("first"), "ok")
        self.assertEqual(client.generate("second"), "ok")
        self.assertEqual([json.loads(body)["max_output_tokens"] for body in calls], [640, 640])
        with self.assertRaises(ProviderError) as caught:
            client.generate("third")
        self.assertEqual(caught.exception.code, "request_budget_exhausted")
        self.assertEqual(len(calls), 2)
        provider.begin_run()
        self.assertEqual(client.generate("new run"), "ok")
        self.assertEqual(len(calls), 3)

    def test_environment_usage_limits_are_bounded(self):
        client = GrokResponsesClient.from_environment({
            "XAI_API_KEY": "fixture-key",
            "XAI_MAX_OUTPUT_TOKENS": "800",
            "XAI_MAX_CALLS_PER_RUN": "4",
        })
        self.assertEqual(client.max_output_tokens, 800)
        self.assertEqual(client.max_requests_per_run, 4)
        for options in (
            {"max_output_tokens": 127},
            {"max_output_tokens": 8193},
            {"max_requests_per_run": 0},
            {"max_requests_per_run": 21},
        ):
            with self.subTest(options=options), self.assertRaises(ValueError):
                GrokResponsesClient("fixture-key", **options)


if __name__ == "__main__":
    unittest.main()