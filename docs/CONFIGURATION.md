<!--
Copyright (C) 2026 Reneê Cruz
SPDX-License-Identifier: AGPL-3.0-only
See LICENSE for the complete license text.
-->

# Configuration

The CLI does not load `.env`. `.env.example` is a reference template; set values in the process environment or a secret manager. Offline `demo` forces mock text, synthetic-tone audio and test-pattern visuals regardless of provider environment settings.

## Provider and localization

- `AI_PROVIDER`: `mock` or `xai`; CLI can also select `--provider`.
- `XAI_API_KEY`: required only when `xai` is explicitly selected.
- `XAI_MODEL`: defaults to `grok-4.7`.
- `XAI_TIMEOUT_SECONDS`: default `30`, greater than 0 and no more than `120`.
- `XAI_MAX_OUTPUT_TOKENS`: default `1200`, integer `128`–`8192`; sent as the Responses API `max_output_tokens` request field.
- `XAI_MAX_CALLS_PER_RUN`: default `10`, integer `1`–`20`; counts HTTP attempts, including the one bounded retry after an explicit 429. The client resets this counter when the pipeline begins each run.
- `PIPELINE_MAX_LOCALES`: default `3`, integer `1`–`10` distinct locale values. The pipeline rejects excessive locale lists before provider calls or output-directory creation.

A run needs one base-script request and one regionalization request for each requested locale other than `en-US`. The pipeline preflights this count against the xAI request limit. Retries also consume that limit. The output-token bound is not a full token/cost ceiling.

The Responses adapter sends `store=false`; this is not a privacy guarantee. Current request parameters and service terms can change; consult the official xAI documentation before live use.

## Speech and media processes

- `TTS_PROVIDER`: `synthetic` or `edge`; the CLI can also select `--tts`.
- `EDGE_TTS_VOICES_JSON`: optional locale-to-voice JSON object.
- `FFMPEG`, `FFPROBE`: optional executable overrides.
- `FFMPEG_TIMEOUT_SECONDS`: default `120`, positive and at most `3600`.
- `FFPROBE_TIMEOUT_SECONDS`: default `15`, positive and at most `3600`.

Timeouts apply to each direct FFmpeg/ffprobe subprocess operation. A timeout kills and waits for that child process and raises a safe diagnostic without logging captured command output. Edge TTS network streaming itself is external and has not been live-validated here.

## Local visual catalogue

Pass `--assets-dir` to a directory with `assets.json`. Each relative local asset needs `id`, `path`, `media_type`, `status`, `source`, `creator`, `license`, and `sha256`. Absolute paths, parent traversal, Windows drive/UNC paths, symlinks, junctions and reparse points are rejected before final path resolution. Hash and metadata checks do not determine legal rights.
