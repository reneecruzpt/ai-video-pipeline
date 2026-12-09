<!--
Copyright (C) 2026 Reneê Cruz
SPDX-License-Identifier: AGPL-3.0-only
See LICENSE for the complete license text.
-->

# AI Video Pipeline

An offline-first pipeline that turns a user-provided topic into a structured short-form script, localized variants, narration, timed captions, a vertical video, and a provenance manifest.

This is an independently maintained public edition derived selectively from the private V15 project. It reuses two generalized technical patterns—round-robin edit planning and streamed TTS word-boundary handling—while keeping private prompts, operating data, brands, account settings, media catalogues, review policies, and publishing code out of the candidate. See `docs/PROVENANCE.md` for the recovery boundary.

## Quick start

Requirements: Python 3.11–3.13, FFmpeg and ffprobe on `PATH`, and an FFmpeg build with `libx264` and `libass`. The offline demo needs no GPU, credentials, or network access.

~~~powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install .
video-pipeline demo --theme "community gardens" --output-dir outputs
~~~

The demo uses a deterministic mock text provider, synthetic tone, and FFmpeg test-pattern visuals. It writes one MP4 for each requested locale and a `run_manifest.json`. The tone is not speech; demo captions follow known scene durations.

`--theme` accepts 1–240 characters. Script titles are limited to 100 characters; the mock provider shortens its displayed topic excerpt so a valid 100- or 240-character topic does not break title validation. By default, at most three distinct locales are allowed.

## What the pipeline implements

- Interchangeable mock and xAI text providers for script generation and regionalization.
- Local JSON structure validation for title, locale, scenes, and narration lengths.
- Synthetic offline audio or optional Edge TTS speech with word-boundary captions.
- Synthetic visuals or hash-checked local visuals with source/creator/license metadata and operator approval attestation.
- CPU FFmpeg H.264/AAC vertical rendering, followed by ffprobe validation of streams, codecs, dimensions, and duration.
- Per-run task/provider, asset, output-size, and SHA-256 provenance records.

The mock/offline flow is implemented and tested locally. xAI and Edge TTS request code is implemented but has only been tested with mocks in this review; live authentication, service behavior, output quality, billing and data handling are not validated. Factual verification, editorial approval, vision review, publishing, and scheduling are not included.

## xAI / Grok integration

Select xAI explicitly; this sends the topic and generated script text to the official Responses API and may incur charges:

~~~powershell
# Set XAI_API_KEY in a protected shell or secret manager before running this command.
video-pipeline run --theme "community gardens" --provider xai --tts synthetic --output-dir outputs
~~~

The adapter uses the Responses endpoint, sends `store=false`, and sets `max_output_tokens`. `store=false` is not a privacy or retention guarantee. Do not send sensitive or unauthorized text. Review the [Responses API reference](https://docs.x.ai/developers/rest-api-reference/inference/responses), [current text best practices](https://docs.grok.com/developers/model-capabilities/text/best-practices), and [pricing](https://docs.x.ai/developers/pricing) before a live request.

Usage controls are environment-configurable and locally enforced:

- `XAI_MAX_OUTPUT_TOKENS`: default 1200, allowed 128–8192.
- `XAI_MAX_CALLS_PER_RUN`: default 10, allowed 1–20 physical request attempts, including the bounded 429 retry.
- `PIPELINE_MAX_LOCALES`: default 3, allowed 1–10 distinct requested locales. The pipeline checks the limit before creating a run; the xAI request budget is also preflighted.
- `XAI_TIMEOUT_SECONDS`: request timeout, greater than 0 and no more than 120 seconds.

The output-token ceiling limits visible answer tokens; it does not cap all reasoning/input usage or guarantee a maximum bill. No live call is made by the offline demo.

## Optional Edge TTS

~~~powershell
python -m pip install ".[edge-tts]"
video-pipeline run --theme "community gardens" --provider mock --tts edge --output-dir outputs
~~~

This sends narration to the online Edge TTS service. It is not part of the offline demo. The adapter consumes streamed word boundaries to build timed captions. Check current service terms and voice availability before use.

## Local visuals and provenance

Supply `--assets-dir` with an `assets.json` file and local media whose hashes match the manifest. Each asset needs an approved status plus source, creator and license metadata. The loader rejects paths outside the assets directory and rejects symlinks, junctions and reparse points before resolving paths. Approval fields are an operator attestation, not a legal determination. The project does not download stock media or determine usage rights for you.

FFmpeg and ffprobe operations use bounded timeouts. Defaults are 120 seconds for FFmpeg and 15 seconds for ffprobe; `FFMPEG_TIMEOUT_SECONDS` and `FFPROBE_TIMEOUT_SECONDS` accept positive values up to one hour. A timeout is recorded as a safe diagnostic and an incomplete render fails validation.

## Configuration and `.env.example`

`.env.example` is a reference template only. The application does **not** load `.env` automatically. Set selected values in the process environment or a secret manager. Never commit a filled `.env`, API key, credential, or local asset catalogue. See `docs/CONFIGURATION.md` for all names and bounds.

## Run manifest and privacy limits

The manifest says whether the theme text appears directly in the manifest, records a SHA-256 digest, explicitly labels that digest as **not anonymization**, and warns that generated scripts/audio/captions/video may contain the topic. A digest can be guessable for common or low-entropy topics. Review and protect the complete run directory before sharing it.

## Origin, changelog, and responsible use

The private V15 predecessor was documented as under development from April 2026. This release candidate is a selective, independently maintained derivative, not a public copy of the production operation. `CHANGELOG.md` records preparation for a first release; no release has been published.

Review generated facts, translations, accessibility, suitability, asset rights and service terms before use. Model output is not independent human validation. There is no automatic publishing path.

## License, commercial use, and network deployments

The first-party files in this public edition are licensed under the GNU Affero General Public License, version 3 only (`AGPL-3.0-only`). See [LICENSE](LICENSE). The license permits commercial use subject to its terms. If a modified version is operated so users interact with it over a network, Section 13 requires those users to be offered the corresponding source under the AGPL. This command-line release has no hosted service.

The AGPL applies only to the first-party files in this candidate. It does not relicense the private V15 predecessor, its excluded prompts, marks, production settings, data, strategies, or other components not included here. Third-party dependencies and external tools remain under their own licenses; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Alternative licensing terms may be discussed with the applicable copyright holders. This statement is not a price, contract, or offer. Contributions are not automatically available for relicensing; see [CONTRIBUTING.md](CONTRIBUTING.md).

## Roadmap

The remaining release checks are independent CI execution on the declared platform matrix, final review of third-party distribution terms, and separately authorized live-integration validation. The project does not imply unimplemented factual, editorial, vision-review, or publishing features.

## Project documents

- Architecture: `docs/ARCHITECTURE.md`
- Configuration: `docs/CONFIGURATION.md`
- Asset manifest: `docs/ASSET_MANIFEST.md`
- Code provenance: `docs/PROVENANCE.md`
- Roadmap: `docs/ROADMAP.md`
- Security: `SECURITY.md`
- License: `LICENSE`
- Third-party notices: `THIRD_PARTY_NOTICES.md`

