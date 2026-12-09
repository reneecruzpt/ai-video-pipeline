# Copyright (C) 2026 Reneê Cruz
# SPDX-License-Identifier: AGPL-3.0-only
# See LICENSE for the complete license text.

import hashlib
import json
import tempfile
import unittest
import stat
from types import SimpleNamespace
from pathlib import Path

from ai_video_pipeline.media.assets import (
    AssetManifestError,
    _is_reparse_info,
    load_approved_assets,
)


class AssetManifestTests(unittest.TestCase):
    def _fixture(self, root, *, status="approved", relative="frame.jpg", content=b"fixture"):
        media = root / relative
        media.parent.mkdir(parents=True, exist_ok=True)
        media.write_bytes(content)
        digest = hashlib.sha256(content).hexdigest()
        manifest = {
            "assets": [{
                "id": "fixture-1",
                "path": relative,
                "media_type": "image",
                "status": status,
                "source": "synthetic test fixture",
                "creator": "test suite",
                "license": "CC0 test-only fixture",
                "sha256": digest,
                "tags": ["test"],
            }]
        }
        (root / "assets.json").write_text(json.dumps(manifest), encoding="utf-8")
        return manifest

    def test_accepts_local_asset_with_explicit_provenance_and_matching_hash(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self._fixture(root)
            assets = load_approved_assets(root)
            self.assertEqual(len(assets), 1)
            self.assertEqual(assets[0].asset_id, "fixture-1")
            self.assertEqual(assets[0].license, "CC0 test-only fixture")

    def test_rejects_unapproved_asset_and_hash_mismatch(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self._fixture(root, status="unknown")
            with self.assertRaises(AssetManifestError):
                load_approved_assets(root)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manifest = self._fixture(root)
            manifest["assets"][0]["sha256"] = "0" * 64
            (root / "assets.json").write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaises(AssetManifestError):
                load_approved_assets(root)

    def test_rejects_path_escape(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "assets"
            root.mkdir()
            outside = Path(temp) / "outside.jpg"
            outside.write_bytes(b"fixture")
            self._fixture(root, relative="../outside.jpg")
            with self.assertRaises(AssetManifestError):
                load_approved_assets(root)

    def test_rejects_windows_and_posix_absolute_or_parent_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "assets"
            root.mkdir()
            for unsafe in ("../outside.jpg", r"..\outside.jpg", r"C:\outside.jpg", r"\\server\share\outside.jpg"):
                with self.subTest(path=unsafe):
                    manifest = self._fixture(root)
                    manifest["assets"][0]["path"] = unsafe
                    (root / "assets.json").write_text(json.dumps(manifest), encoding="utf-8")
                    with self.assertRaises(AssetManifestError):
                        load_approved_assets(root)

    def test_rejects_internal_symlink_before_resolving_target(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "assets"
            root.mkdir()
            manifest = self._fixture(root)
            target = root / "frame.jpg"
            link = root / "linked-frame.jpg"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError) as exc:
                self.skipTest(f"Symlink creation unavailable on this host: {type(exc).__name__}")
            manifest["assets"][0]["path"] = "linked-frame.jpg"
            (root / "assets.json").write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(AssetManifestError, "symlink, junction, or reparse"):
                load_approved_assets(root)

    def test_windows_reparse_attribute_is_recognized_portably(self):
        info = SimpleNamespace(st_mode=stat.S_IFREG, st_file_attributes=0x400)
        self.assertTrue(_is_reparse_info(info))

    def test_junction_marker_is_recognized_portably(self):
        info = SimpleNamespace(st_mode=stat.S_IFREG, st_file_attributes=0)
        junction = SimpleNamespace(is_junction=lambda: True)
        self.assertTrue(_is_reparse_info(info, junction))


if __name__ == "__main__":
    unittest.main()