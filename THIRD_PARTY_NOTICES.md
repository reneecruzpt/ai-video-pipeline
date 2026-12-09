<!--
Copyright (C) 2026 Reneê Cruz
SPDX-License-Identifier: AGPL-3.0-only
See LICENSE for the complete license text.
-->

# Third-party notices

First-party candidate files are © 2026 Reneê Cruz and licensed under AGPL-3.0-only; see `LICENSE`. That notice covers only this public candidate. It does not cover the private predecessor or excluded material.

No third-party source package, media, fonts, model weights, or compiled binaries are bundled. The following inventory reflects the optional Edge TTS dependency closure observed during validation on 2026-12-09; transitive versions may differ when a user installs the extra because the project has no lock file.

| Package | Scope | Observed version | Declared license | Upstream |
|---|---|---:|---|---|
| edge-tts | Optional direct dependency | 7.4.2 | LGPL-3.0-only AND MIT | [Source and license](https://github.com/rany2/edge-tts/tree/7.4.2) |
| aiohttp | Transitive | 3.14.5 | Apache-2.0 AND MIT | [PyPI](https://pypi.org/project/aiohttp/) |
| certifi | Transitive | 2026.11.20 | MPL-2.0 | [PyPI](https://pypi.org/project/certifi/) |
| tabulate | Transitive | 0.10.0 | MIT | [PyPI](https://pypi.org/project/tabulate/) |
| typing-extensions | Transitive | 4.16.0 | PSF-2.0 | [PyPI](https://pypi.org/project/typing-extensions/) |
| aiohappyeyeballs | Transitive | 2.7.1 | PSF-2.0 | [PyPI](https://pypi.org/project/aiohappyeyeballs/) |
| aiosignal | Transitive | 1.4.0 | Apache-2.0 | [PyPI](https://pypi.org/project/aiosignal/) |
| attrs | Transitive | 26.1.0 | MIT | [PyPI](https://pypi.org/project/attrs/) |
| frozenlist | Transitive | 1.8.0 | Apache-2.0 | [PyPI](https://pypi.org/project/frozenlist/) |
| multidict | Transitive | 7.2.1 | Apache-2.0 | [PyPI](https://pypi.org/project/multidict/) |
| propcache | Transitive | 0.5.4 | Apache-2.0 | [PyPI](https://pypi.org/project/propcache/) |
| yarl | Transitive | 1.25.1 | Apache-2.0 | [PyPI](https://pypi.org/project/yarl/) |
| idna | Transitive | 3.21 | BSD-3-Clause | [PyPI](https://pypi.org/project/idna/) |

The `Apache-2.0` identifiers above apply only to third-party dependency licenses. The first-party candidate files are licensed under `AGPL-3.0-only`.

- Python runtime: standard library only.
- Build backend: setuptools `>=77.0.3` (build-time only; MIT; not vendored).
- GitHub Actions: `actions/checkout` pinned to `3d3c42e5aac5ba805825da76410c181273ba90b1` and `actions/setup-python` pinned to `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` (MIT upstream; not bundled).
- xAI: direct HTTPS REST calls; no xAI SDK is bundled. Provider/service terms govern use of the service, not the license of this client source.
- FFmpeg, ffprobe, libx264, and libass: external system tools, not bundled. FFmpeg's license depends on build options; enabling GPL components changes the applicable license, and x264 is offered under GPL-2.0 or a separate commercial license. Users must review the exact distribution/build they install. This project does not convey rights to those binaries or codecs.

If a later release vendors dependency source or binaries, its exact versions, notices, license texts, build flags, and compatibility must be re-audited before distribution.
