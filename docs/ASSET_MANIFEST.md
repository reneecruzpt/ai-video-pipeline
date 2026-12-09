<!--
Copyright (C) 2026 Reneê Cruz
SPDX-License-Identifier: AGPL-3.0-only
See LICENSE for the complete license text.
-->

# Local visual asset manifest

Local visuals are never copied into this source distribution. Supply your own files in a separate directory and confirm their rights before marking them approved.

Place an assets.json file beside the media. Each entry must include:
- id: stable local identifier
- path: relative file path inside the asset directory
- media_type: image or video
- status: approved
- source: creator-owned source or stable source record
- creator: asset creator or rights holder
- license: license or written permission basis
- sha256: lowercase SHA-256 of the exact media file
- tags: optional descriptive labels retained for provenance; selection is currently round-robin

Example structure:

~~~json
{
  "assets": [
    {
      "id": "visual-001",
      "path": "images/scene-one.jpg",
      "media_type": "image",
      "status": "approved",
      "source": "local rights record",
      "creator": "rights holder",
      "license": "license name and terms",
      "sha256": "replace-with-the-file-sha256",
      "tags": ["garden", "plants"]
    }
  ]
}
~~~

Paths that escape the asset directory, links/reparse points, unsupported extensions, missing fields, unknown rights status, and hash mismatches are rejected. The pipeline does not independently confirm the source or legal scope of a license. The operator is responsible for preserving the rights record for each component.