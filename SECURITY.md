<!--
Copyright (C) 2026 Reneê Cruz
SPDX-License-Identifier: AGPL-3.0-only
See LICENSE for the complete license text.
-->

# Security policy

This project has no account, upload, or publishing integration. Its offline demo uses no credentials or network.

## Supported versions

Security reports should identify the exact candidate version or commit and relevant environment. The project does not claim that every supported Python/platform matrix has already been executed; consult the release-candidate validation report for observed runs.

## Reporting a vulnerability privately

Please do not publish exploitable details in public issues or discussions. First check whether maintainers have enabled GitHub Private Vulnerability Reporting for the repository; this project does not assume or claim that feature is enabled. If no private reporting channel is shown, ask the maintainer to provide one without disclosing exploit details publicly. The project currently publishes no security contact address.

A useful private report includes the affected version, environment, impact, minimal reproduction steps, and any known mitigation. Remove credentials, personal data, and unrelated production information before sharing. There is no promised response timeline until maintainers establish one.

## Runtime security notes

The xAI adapter is opt-in. It reads `XAI_API_KEY` only when selected, never prints or writes the key, and sends request text to the official xAI Responses API. Requests set `store=false`; this is not a privacy or retention guarantee. Check current provider terms before sending sensitive text.

The optional Edge TTS adapter sends narration to the Edge TTS online service. Do not send text you are not allowed to share with that service. It is not enabled by the offline demo.

Local visuals are accepted only when the adjacent `assets.json` declares approved status, source, creator, license, and a matching SHA-256 digest. Path validation rejects symlinks, junctions, and reparse points in the assets path. Approval metadata is an operator attestation, not an independent rights determination.

The renderer uses bounded FFmpeg/ffprobe subprocess timeouts, argument arrays, and `shell=False`. Review each run manifest and asset provenance before sharing outputs. Never commit keys, cookies, account identifiers, private prompts, generated media, or private run manifests.
