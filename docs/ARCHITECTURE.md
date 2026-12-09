<!--
Copyright (C) 2026 Reneê Cruz
SPDX-License-Identifier: AGPL-3.0-only
See LICENSE for the complete license text.
-->

# Architecture

The CLI delegates to one pipeline runner for offline demos and configured runs.

1. A selected `TextProvider` generates a JSON script from the user theme.
2. Local structural validation checks title/locale, scene count, and narration size.
3. The same provider interface regionalizes the validated script for each requested locale. The requested count is checked before work starts; xAI requests are preflighted against a per-run request-attempt limit.
4. A `SpeechProvider` returns audio and timed caption cues. Synthetic speech provides a deterministic tone and scene-level captions. The optional Edge TTS adapter streams online audio and word-boundary events.
5. Visuals are an FFmpeg test pattern or a local asset catalogue. Relative paths are checked for traversal and links/reparse points before resolution; metadata and file SHA-256 are checked.
6. Bounded FFmpeg/ffprobe operations render vertical H.264/AAC with burned captions. The completed output is probed for both streams, required codecs, configured dimensions, and duration tolerance. An incomplete/invalid file is a failed stage.
7. A run manifest records task/provider, asset rights metadata, and artifact file hashes. It marks that topic text is not in the manifest, warns that generated files can contain it, and does not present its topic digest as anonymization.

Offline `demo` forces mock text, synthetic speech, and synthetic visuals through these same stage interfaces. It has no provider or TTS network calls.

## Resource limits

The CLI defaults to at most three locales, 1200 visible xAI output tokens, and ten xAI HTTP attempts per pipeline run (including one bounded explicit-429 retry). Environment variables can tune these values only within the documented hard limits. FFmpeg and ffprobe subprocesses have separate configurable timeouts. `.env.example` is documentation only; the application does not load it automatically.
