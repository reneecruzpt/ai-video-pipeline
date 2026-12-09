# Copyright (C) 2026 Reneê Cruz
# SPDX-License-Identifier: AGPL-3.0-only
# See LICENSE for the complete license text.

from __future__ import annotations

import math
import subprocess
from pathlib import Path
from typing import Sequence

DEFAULT_FFMPEG_TIMEOUT_SECONDS = 120.0
DEFAULT_FFPROBE_TIMEOUT_SECONDS = 15.0
MAX_MEDIA_PROCESS_TIMEOUT_SECONDS = 3600.0


class MediaProcessTimeoutError(RuntimeError):
    """Safe diagnostic raised after a media subprocess exceeds its configured timeout."""

    code = "media_process_timeout"

    def __init__(self, tool: str, operation: str, timeout_seconds: float) -> None:
        self.tool = tool
        self.operation = operation
        self.timeout_seconds = timeout_seconds
        self.safe_diagnostic = (
            f"{tool} timed out during {operation} after {timeout_seconds:g} seconds; "
            "the subprocess was terminated."
        )
        super().__init__(self.safe_diagnostic)


def validate_timeout_seconds(value: float | str, *, setting_name: str) -> float:
    try:
        timeout = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{setting_name} must be a positive number of seconds.") from None
    if not math.isfinite(timeout) or not 0 < timeout <= MAX_MEDIA_PROCESS_TIMEOUT_SECONDS:
        raise ValueError(
            f"{setting_name} must be greater than 0 and no more than "
            f"{MAX_MEDIA_PROCESS_TIMEOUT_SECONDS:g} seconds."
        )
    return timeout


def run_media_process(
    command: Sequence[str],
    *,
    timeout_seconds: float,
    tool: str,
    operation: str,
    cwd: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    timeout = validate_timeout_seconds(timeout_seconds, setting_name=f"{tool} timeout")
    try:
        return subprocess.run(
            list(command),
            cwd=cwd,
            check=False,
            capture_output=True,
            text=True,
            shell=False,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        # subprocess.run kills and waits for the direct child before raising.
        # Do not expose captured command output, which may contain local paths.
        raise MediaProcessTimeoutError(tool, operation, timeout) from None
