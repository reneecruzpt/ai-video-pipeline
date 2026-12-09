# Copyright (C) 2026 Reneê Cruz
# SPDX-License-Identifier: AGPL-3.0-only
# See LICENSE for the complete license text.

from __future__ import annotations

import hashlib
import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

from .captions import build_srt
from .constraints import DEFAULT_MAX_LOCALES, HARD_MAX_LOCALES
from .media.assets import VisualAsset
from .media.render import FFmpegRenderer
from .providers.base import TextProvider
from .scripts import VideoScript, generate_script, regionalize_script
from .tts.base import SpeechProvider


SOURCE_SNAPSHOT = "9247bf051f95f9258013a4efa8373c9b1557ff5b"
BASE_LOCALE = "en-US"


class PipelineRunError(RuntimeError):
    """Raised when an integrated pipeline stage fails."""


def run_pipeline(
    *,
    theme: str,
    output_dir: Path,
    provider: TextProvider,
    speech_provider: SpeechProvider,
    renderer: FFmpegRenderer,
    locales: Sequence[str] = ("en-US", "pt-BR", "es-ES"),
    visuals: Sequence[VisualAsset] = (),
    run_id: str | None = None,
    max_locales: int = DEFAULT_MAX_LOCALES,
) -> Path:
    if not isinstance(theme, str) or not theme.strip():
        raise ValueError("Theme must not be empty.")
    normalized_locales = list(dict.fromkeys(locales))
    if not normalized_locales:
        raise ValueError("Request at least one output locale.")
    if isinstance(max_locales, bool) or not isinstance(max_locales, int) or not 1 <= max_locales <= HARD_MAX_LOCALES:
        raise ValueError(f"max_locales must be an integer from 1 to {HARD_MAX_LOCALES}.")
    if len(normalized_locales) > max_locales:
        raise ValueError(f"This run permits at most {max_locales} distinct locales.")
    if getattr(provider, "name", "") == "xai":
        required_calls = 1 + sum(locale != BASE_LOCALE for locale in normalized_locales)
        call_limit = getattr(provider, "max_calls_per_run", None)
        if isinstance(call_limit, int) and required_calls > call_limit:
            raise ValueError(
                f"This run needs {required_calls} xAI requests, above XAI_MAX_CALLS_PER_RUN={call_limit}."
            )
    begin_run = getattr(provider, "begin_run", None)
    if callable(begin_run):
        begin_run()
    run_id = run_id or uuid.uuid4().hex
    if not run_id.replace("-", "").isalnum() or len(run_id) > 80:
        raise ValueError("Run ID may contain only letters, digits, and hyphens.")
    run_root = Path(output_dir).resolve() / run_id
    run_root.mkdir(parents=True, exist_ok=False)

    task_log: list[dict[str, str]] = []
    try:
        base_script = generate_script(theme, BASE_LOCALE, provider)
        task_log.append({"task": "script.generate", "locale": BASE_LOCALE})
        variants: dict[str, VideoScript] = {}
        for locale in normalized_locales:
            if locale == BASE_LOCALE:
                variants[locale] = base_script
            else:
                variants[locale] = regionalize_script(base_script, locale, provider)
                task_log.append({"task": "script.regionalize", "locale": locale})

        results: list[dict[str, object]] = []
        for locale, script in variants.items():
            locale_dir = run_root / locale
            locale_dir.mkdir(parents=True, exist_ok=False)
            script_path = locale_dir / "script.json"
            script_path.write_text(
                json.dumps(script.as_dict(), ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            speech = speech_provider.synthesize(script, locale_dir)
            captions_path = locale_dir / "captions.srt"
            captions_path.write_text(
                build_srt(speech.cues, speech.duration_seconds),
                encoding="utf-8",
                newline="\n",
            )
            render_result = renderer.render(
                audio_path=speech.audio_path,
                captions_path=captions_path,
                duration_seconds=speech.duration_seconds,
                output_path=locale_dir / "video.mp4",
                visuals=visuals,
            )
            results.append(
                {
                    "locale": locale,
                    "script_file": _artifact_record(script_path, run_root),
                    "audio_file": _artifact_record(speech.audio_path, run_root),
                    "captions_file": _artifact_record(captions_path, run_root),
                    "video_file": _artifact_record(render_result.video_path, run_root),
                    "duration_seconds": round(render_result.duration_seconds, 3),
                    "tts": {"provider": speech.provider, "voice": speech.voice},
                    "visual_source": "approved-local" if visuals else "synthetic-test-pattern",
                    "visual_segments": list(render_result.visual_segments),
                }
            )

        manifest = {
            "schema_version": 1,
            "run_id": run_id,
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "pipeline_version": "0.2.1rc1",
            "source_provenance": {
                "v15_snapshot": SOURCE_SNAPSHOT,
                "recovered_components": [
                    "generic round-robin edit planning",
                    "streamed TTS word-boundary caption timing",
                ],
            },
            "input": {
                "theme_sha256": hashlib.sha256(theme.encode("utf-8")).hexdigest(),
                "theme_text_in_manifest": False,
                "theme_sha256_is_anonymization": False,
                "generated_artifacts_may_contain_theme": True,
            },
            "ai_provider": {
                "name": provider.name,
                "model": getattr(provider, "model", "unspecified"),
                "tasks": task_log,
            },
            "visual_assets": [
                {
                    "id": asset.asset_id,
                    "sha256": asset.sha256,
                    "source": asset.source,
                    "creator": asset.creator,
                    "license": asset.license,
                    "approved": True,
                }
                for asset in visuals
            ],
            "outputs": results,
        }
        manifest_path = run_root / "run_manifest.json"
        _write_json_atomically(manifest_path, manifest)
        return run_root
    except Exception as exc:
        _write_failure_manifest(run_root, run_id, theme, provider, task_log, exc)
        raise


def _artifact_record(path: Path, run_root: Path) -> dict[str, object]:
    return {
        "path": path.relative_to(run_root).as_posix(),
        "bytes": path.stat().st_size,
        "sha256": _sha256_file(path),
    }


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_json_atomically(path: Path, value: object) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def _write_failure_manifest(
    run_root: Path,
    run_id: str,
    theme: str,
    provider: TextProvider,
    task_log: list[dict[str, str]],
    error: Exception,
) -> None:
    safe_error = error.__class__.__name__
    manifest = {
        "schema_version": 1,
        "run_id": run_id,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "pipeline_version": "0.2.1rc1",
        "status": "failed",
        "input": {
            "theme_sha256": hashlib.sha256(theme.encode("utf-8")).hexdigest(),
            "theme_text_in_manifest": False,
            "theme_sha256_is_anonymization": False,
            "generated_artifacts_may_contain_theme": True,
        },
        "ai_provider": {
            "name": provider.name,
            "model": getattr(provider, "model", "unspecified"),
            "tasks": task_log,
        },
        "error_type": safe_error,
        "error_message_stored": False,
        "safe_diagnostic": getattr(error, "safe_diagnostic", None),
    }
    try:
        _write_json_atomically(run_root / "run_manifest.json", manifest)
    except OSError:
        pass


