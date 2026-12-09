# Copyright (C) 2026 Reneê Cruz
# SPDX-License-Identifier: AGPL-3.0-only
# See LICENSE for the complete license text.

from __future__ import annotations

import argparse
import os
from pathlib import Path

from .media.assets import load_approved_assets
from .constraints import DEFAULT_MAX_LOCALES, HARD_MAX_LOCALES
from .media.process import DEFAULT_FFMPEG_TIMEOUT_SECONDS, DEFAULT_FFPROBE_TIMEOUT_SECONDS
from .media.render import FFmpegRenderer
from .pipeline import run_pipeline
from .providers import create_text_provider
from .tts.edge import EdgeTTSProvider
from .tts.synthetic import SyntheticSpeechProvider


DEFAULT_LOCALES = "en-US,pt-BR,es-ES"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="video-pipeline",
        description="Generate and render a short video; the demo is offline by default.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    demo = subparsers.add_parser("demo", help="Run the same pipeline with deterministic offline fixtures.")
    _add_pipeline_arguments(demo, force_offline=True)

    run = subparsers.add_parser("run", help="Run with explicitly selected providers and visuals.")
    _add_pipeline_arguments(run, force_offline=False)
    return parser


def _add_pipeline_arguments(parser: argparse.ArgumentParser, *, force_offline: bool) -> None:
    parser.add_argument("--theme", required=True, help="User-supplied topic text.")
    parser.add_argument("--output-dir", type=Path, default=Path("outputs"))
    parser.add_argument("--locales", default=DEFAULT_LOCALES)
    if not force_offline:
        parser.add_argument("--provider", choices=("mock", "xai"), default=os.environ.get("AI_PROVIDER", "mock"))
        parser.add_argument("--tts", choices=("synthetic", "edge"), default=os.environ.get("TTS_PROVIDER", "synthetic"))
        parser.add_argument("--assets-dir", type=Path)
    parser.set_defaults(force_offline=force_offline)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.force_offline:
        provider_name = "mock"
        tts_name = "synthetic"
        visuals = ()
    else:
        provider_name = args.provider
        tts_name = args.tts
        visuals = load_approved_assets(args.assets_dir) if args.assets_dir else ()

    provider = create_text_provider(provider_name)
    speech = (
        SyntheticSpeechProvider(
            ffmpeg=os.environ.get("FFMPEG", "ffmpeg"),
            timeout_seconds=os.environ.get("FFMPEG_TIMEOUT_SECONDS", str(DEFAULT_FFMPEG_TIMEOUT_SECONDS)),
        )
        if tts_name == "synthetic"
        else EdgeTTSProvider(
            ffprobe=os.environ.get("FFPROBE", "ffprobe"),
            ffprobe_timeout_seconds=os.environ.get(
                "FFPROBE_TIMEOUT_SECONDS", str(DEFAULT_FFPROBE_TIMEOUT_SECONDS)
            ),
        )
    )
    locales = tuple(item.strip() for item in args.locales.split(",") if item.strip())
    renderer = FFmpegRenderer(
        ffmpeg=os.environ.get("FFMPEG", "ffmpeg"),
        ffprobe=os.environ.get("FFPROBE", "ffprobe"),
        ffmpeg_timeout_seconds=os.environ.get(
            "FFMPEG_TIMEOUT_SECONDS", str(DEFAULT_FFMPEG_TIMEOUT_SECONDS)
        ),
        ffprobe_timeout_seconds=os.environ.get(
            "FFPROBE_TIMEOUT_SECONDS", str(DEFAULT_FFPROBE_TIMEOUT_SECONDS)
        ),
    )
    run_root = run_pipeline(
        theme=args.theme,
        output_dir=args.output_dir,
        provider=provider,
        speech_provider=speech,
        renderer=renderer,
        locales=locales,
        visuals=visuals,
        max_locales=_integer_environment_setting(
            "PIPELINE_MAX_LOCALES", DEFAULT_MAX_LOCALES, maximum=HARD_MAX_LOCALES
        ),
    )
    print(f"Completed pipeline run: {run_root}")
    print("Inspect run_manifest.json for execution and asset provenance.")
    if provider_name == "mock":
        print("AI output used deterministic fixtures; no model call was made.")
    if tts_name == "synthetic":
        print("Audio is a synthetic tone, not speech.")
    if not visuals:
        print("Visuals are a synthetic FFmpeg test pattern.")
    return 0


def _integer_environment_setting(name: str, default: int, *, maximum: int) -> int:
    raw = os.environ.get(name, str(default))
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be an integer from 1 to {maximum}.") from None
    if not 1 <= value <= maximum:
        raise ValueError(f"{name} must be an integer from 1 to {maximum}.")
    return value
