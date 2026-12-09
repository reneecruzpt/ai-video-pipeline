<!--
Copyright (C) 2026 Reneê Cruz
SPDX-License-Identifier: AGPL-3.0-only
See LICENSE for the complete license text.
-->

# Changelog

## 0.2.1rc1 — first release candidate preparation

- Fixed mock title limits for topics up to the documented 240-character maximum.
- Added configurable FFmpeg/ffprobe timeouts, safe timeout diagnostics, and final video stream/duration validation.
- Rejected symlinks, junctions, and reparse points before resolving asset paths; added cross-platform path cases.
- Added bounded xAI output-token, request-attempt, and per-run locale limits using the Responses API parameters.
- Clarified manifest topic fields and the fact that generated artifacts may contain the topic.
- Expanded `.gitignore`, CI permissions/timeouts/platform matrix, and private vulnerability-reporting guidance.
- Improved the English quick start and documented configuration limits and unvalidated live integrations.
- Applied AGPL-3.0-only to the public candidate, added per-file notices, PEP 639 metadata, and a third-party compatibility audit.

This remains a release candidate. No remote repository has been created and no public release has been published.

