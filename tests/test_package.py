import json
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from scripts.package import ROOT, build, source_files


class DistributionTests(unittest.TestCase):
    def test_release_selects_templates_and_excludes_private_files(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            expected = {
                "docs/api.md",
                "docs/mcp.md",
                "live/src/server/openapi.json",
                "live/src/server/query.js",
                "live/.openai/hosting.example.json",
            }
            private = {
                "data/china/local-notes.json",
                "live/.openai/hosting.json",
                "live/.env",
                "live/.dev.vars",
                "live/.local/state.sqlite",
                "live/wrangler.toml",
                "live/.wrangler/state/config.json",
                "live/node_modules/library/index.js",
                "docs/resume.md",
                "web/data/index.json",
            }
            for name in private | expected:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            (root / "live/src/bypass.json").symlink_to(root / "live/.openai/hosting.json")
            self.assertEqual(set(source_files(root)), expected)

    def test_checkout_ignores_untracked_files_even_in_allowed_directories(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "--quiet"], cwd=root, check=True)
            (root / "docs").mkdir()
            (root / "docs/public.md").touch()
            (root / "docs/local-notes.md").touch()
            subprocess.run(["git", "add", "docs/public.md"], cwd=root, check=True)
            self.assertEqual(set(source_files(root)), {"docs/public.md"})

    def test_release_preserves_code_and_data_notices(self):
        with TemporaryDirectory() as directory:
            replay = Path(directory)
            (replay / "index.json").write_text(json.dumps({"schema_version": 2, "series": []}))
            dest = replay / "release.zip"
            build(dest, replay)
            with ZipFile(dest) as archive:
                for name in (
                    "README.en.md",
                    "LICENSE",
                    "COPYRIGHT.md",
                    "docs/data-sources.md",
                    "docs/NAB-LICENSE.txt",
                    "docs/traffic-watch-check-v40.html",
                    "docs/traffic-watch-check-url.html",
                    "data/studies/cold-citations.json",
                    "data/studies/cold-directory.json",
                    "data/studies/cold-combined-owners.json",
                    "data/studies/cold-combined-audit.json",
                    "data/studies/cold-combined-controls.json",
                    "data/studies/cold-inventory.json",
                    "data/studies/cold-inventory-owners.json",
                    "data/studies/cold-inventory-21.json",
                    "data/studies/cold-inventory-22.json",
                    "data/studies/cold-inventory-audit.json",
                    "data/studies/cold-citations-05.json",
                    "data/studies/cold-control-06.json",
                    "data/studies/cold-issue-links.json",
                    "data/studies/cold-link-lock.json",
                    "data/studies/cold-link-reference.json",
                    "data/studies/cold-activity-replay.json",
                    "live/src/blind/portable.html",
                    "live/src/data/cold-catalog.json",
                ):
                    self.assertEqual(
                        archive.read(f"traffic-watch/{name}"), (ROOT / name).read_bytes()
                    )

    def test_corrupt_replay_cannot_replace_a_valid_archive(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            dest = root / "existing.zip"
            dest.write_bytes(b"previous release")
            series = "series/test-0000000000000000.json"
            (root / "series").mkdir()
            (root / series).write_text("{}")
            (root / "index.json").write_text(
                json.dumps({"schema_version": 2, "series": [{"file": series}]})
            )
            with self.assertRaisesRegex(ValueError, "checksum"):
                build(dest, root)
            self.assertEqual(dest.read_bytes(), b"previous release")
