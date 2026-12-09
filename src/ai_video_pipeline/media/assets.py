# Copyright (C) 2026 Reneê Cruz
# SPDX-License-Identifier: AGPL-3.0-only
# See LICENSE for the complete license text.

from __future__ import annotations

import hashlib
import json
import os
import stat
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
from typing import Any


IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
VIDEO_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm"}


class AssetManifestError(ValueError):
    """Raised when a local visual lacks safe path or rights provenance."""


@dataclass(frozen=True)
class VisualAsset:
    asset_id: str
    path: Path
    media_type: str
    source: str
    creator: str
    license: str
    sha256: str
    tags: tuple[str, ...]


def load_approved_assets(asset_dir: Path) -> tuple[VisualAsset, ...]:
    requested_root = Path(asset_dir)
    _reject_reparse_components(requested_root, label="assets directory")
    try:
        root = requested_root.resolve(strict=True)
    except (OSError, RuntimeError):
        raise AssetManifestError("Assets directory could not be resolved safely.") from None
    if not root.is_dir():
        raise AssetManifestError("Assets directory must be a regular directory.")

    manifest_path = root / "assets.json"
    _reject_reparse_components(manifest_path, label="assets.json")
    if not manifest_path.is_file():
        raise AssetManifestError("Local visuals require a regular assets.json file.")
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise AssetManifestError("assets.json could not be read as valid UTF-8 JSON.") from None
    if not isinstance(payload, dict) or set(payload) != {"assets"} or not isinstance(payload["assets"], list):
        raise AssetManifestError("assets.json must contain only an assets array.")
    if not payload["assets"] or len(payload["assets"]) > 100:
        raise AssetManifestError("Provide between 1 and 100 visual assets.")
    output: list[VisualAsset] = []
    seen_ids: set[str] = set()
    for item in payload["assets"]:
        if not isinstance(item, dict):
            raise AssetManifestError("Every asset entry must be an object.")
        required = {"id", "path", "media_type", "status", "source", "creator", "license", "sha256"}
        if not required.issubset(item):
            raise AssetManifestError(
                "Every asset needs id, path, media_type, status, source, creator, license, and sha256."
            )
        asset_id = _required_text(item["id"], "id")
        if asset_id in seen_ids:
            raise AssetManifestError("Asset IDs must be unique.")
        seen_ids.add(asset_id)
        if item["status"] != "approved":
            raise AssetManifestError(f"Asset {asset_id} is not marked approved.")
        relative = _portable_relative_path(_required_text(item["path"], "path"))
        lexical_path = root / relative
        # Inspect the lexical path before resolving it so in-root symlinks and
        # Windows junction/reparse components cannot disappear during resolve().
        _reject_reparse_components(lexical_path, label=f"asset {asset_id}")
        try:
            path = lexical_path.resolve(strict=True)
        except (OSError, RuntimeError):
            raise AssetManifestError(f"Asset {asset_id} could not be resolved safely.") from None
        try:
            path.relative_to(root)
        except ValueError:
            raise AssetManifestError("Asset path escapes the assets directory.") from None
        if not path.is_file():
            raise AssetManifestError(f"Asset {asset_id} must be a regular local file.")
        media_type = _required_text(item["media_type"], "media_type").lower()
        suffix = path.suffix.lower()
        if media_type == "image" and suffix not in IMAGE_SUFFIXES:
            raise AssetManifestError(f"Asset {asset_id} image extension is not supported.")
        if media_type == "video" and suffix not in VIDEO_SUFFIXES:
            raise AssetManifestError(f"Asset {asset_id} video extension is not supported.")
        if media_type not in {"image", "video"}:
            raise AssetManifestError(f"Asset {asset_id} media_type must be image or video.")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        expected_digest = _required_text(item["sha256"], "sha256").lower()
        if digest != expected_digest:
            raise AssetManifestError(f"Asset {asset_id} SHA-256 does not match assets.json.")
        tags_raw = item.get("tags", [])
        if not isinstance(tags_raw, list) or any(not isinstance(tag, str) for tag in tags_raw):
            raise AssetManifestError(f"Asset {asset_id} tags must be a list of strings.")
        output.append(
            VisualAsset(
                asset_id=asset_id,
                path=path,
                media_type=media_type,
                source=_required_text(item["source"], "source"),
                creator=_required_text(item["creator"], "creator"),
                license=_required_text(item["license"], "license"),
                sha256=digest,
                tags=tuple(" ".join(tag.split()) for tag in tags_raw if tag.strip()),
            )
        )
    return tuple(output)


def _portable_relative_path(raw: str) -> Path:
    windows_path = PureWindowsPath(raw)
    if (
        raw.startswith(("/", "\\"))
        or windows_path.is_absolute()
        or windows_path.drive
        or any(part == ".." for part in raw.replace("\\", "/").split("/"))
    ):
        raise AssetManifestError("Asset paths must stay relative to the assets directory.")
    parts = [part for part in raw.replace("\\", "/").split("/") if part not in ("", ".")]
    if not parts or any(":" in part for part in parts):
        raise AssetManifestError("Asset paths must be portable relative file paths.")
    return Path(*parts)


def _required_text(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise AssetManifestError(f"Asset field {label} must be a non-empty string.")
    return value.strip()


def _reject_reparse_components(path: Path, *, label: str) -> None:
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = Path.cwd() / candidate
    current = Path(candidate.anchor)
    for part in candidate.parts[1:]:
        if part in ("", "."):
            continue
        if part == "..":
            current = current.parent
            continue
        current = current / part
        if not os.path.lexists(current):
            break
        try:
            info = current.lstat()
        except OSError:
            raise AssetManifestError(f"{label} path could not be inspected safely.") from None
        if _is_reparse_info(info, current):
            raise AssetManifestError(f"{label} path must not contain a symlink, junction, or reparse point.")


def _is_reparse_point(path: Path) -> bool:
    try:
        info = Path(path).lstat()
    except OSError:
        return False
    return _is_reparse_info(info, Path(path))


def _is_reparse_info(info: Any, path: Path | None = None) -> bool:
    if stat.S_ISLNK(info.st_mode):
        return True
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    if getattr(info, "st_file_attributes", 0) & reparse_flag:
        return True
    is_junction = getattr(path, "is_junction", None) if path is not None else None
    try:
        return bool(is_junction()) if callable(is_junction) else False
    except OSError:
        return True
