"""Build a shareable ZIP from source and the current replay manifest."""

import argparse
import json
import re
import subprocess
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
# The release is also built from extracted archives, without a Git index.
# Keep the inclusion policy explicit so local credentials are never copied.
SOURCE_GLOBS = (
    "traffic_watch/**/*.py",
    "tests/**/*.py",
    "scripts/*.py",
    "scripts/*.mjs",
    "data/studies/features.json",
    "data/studies/predictions.json",
    "data/studies/temporal.json",
    "data/studies/sectors.json",
    "data/studies/sector-predictions.json",
    "data/studies/topics.json",
    "data/studies/directory.json",
    "data/studies/domestic-holdouts.json",
    "data/studies/annual-growth.json",
    "data/studies/precision-inputs.json",
    "data/studies/precision-models.json",
    "data/studies/precision-results.json",
    "data/studies/horizons.json",
    "data/studies/reach-results.json",
    "data/studies/regional-results.json",
    "data/studies/dap-calibration.json",
    "data/studies/monthly-results.json",
    "data/studies/lean-results.json",
    "data/studies/market-results.json",
    "data/studies/lean-archive.json",
    "data/studies/provider-study.json",
    "data/studies/cn-months.json",
    "data/studies/cn-external.json",
    "data/studies/cn-extra-months.json",
    "data/studies/cn-history.json",
    "data/studies/cn-history-results.json",
    "data/studies/cold-reference.tsv",
    "data/studies/cold-activity-*.json",
    "data/studies/cold-followup.json",
    "data/studies/cold-publications.json",
    "data/studies/cold-civic-*.json",
    "data/studies/cold-cadence.json",
    "data/studies/cold-citations.json",
    "data/studies/cold-citations-05.json",
    "data/studies/cold-control-06.json",
    "data/studies/cold-controls.json",
    "data/studies/cold-directory.json",
    "data/studies/cold-combined-*.json",
    "data/studies/cold-inventory.json",
    "data/studies/cold-inventory-*.json",
    "data/studies/cold-issue-calendar.json",
    "data/studies/cold-issue-links.json",
    "data/studies/cold-link-lock.json",
    "data/studies/cold-link-reference.json",
    "data/studies/cold-lock-*.json",
    "data/studies/cold-product-*.json",
    "data/studies/cold-check-*.json",
    "data/studies/cold-pairs.json",
    "data/studies/cold-publisher-*.json",
    "data/studies/cold-owner-*.json",
    "data/studies/cold-replay.json",
    "data/studies/cold-cn-home-*.json",
    "data/studies/cold-cn-review-*.json",
    "data/studies/cold-journals-01.json",
    "data/studies/cold-journal-observations.json",
    "data/studies/small-home.json",
    "data/studies/small-replay.json",
    "data/studies/small-blind1.json",
    "data/studies/small-v36.json",
    "data/studies/small-links.json",
    "data/studies/small-links-results.json",
    "data/studies/small-discovery.json",
    "data/studies/small-widget.json",
    "data/studies/small-partial.json",
    "data/studies/small-partial-results.json",
    "data/studies/public-51.json",
    "data/studies/waline-bounds.json",
    "data/studies/legado-bounds.json",
    "data/studies/small-graph.json",
    "data/studies/small-bands.json",
    "data/studies/small-information.json",
    "data/studies/small-current.json",
    "data/studies/thiscute-schedule.json",
    "data/studies/thiscute-prior.json",
    "data/studies/thiscute-bounds.json",
    "data/studies/cuger-months.json",
    "data/studies/plausible-prior-*.json",
    "data/studies/plausible-months.json",
    "data/studies/small-network.json",
    "data/studies/small-exclusions.json",
    "data/studies/small-capacity.json",
    "data/studies/owner-charts.json",
    "data/studies/ga4-views.json",
    "data/studies/pgsty-months.json",
    "data/studies/pgsty-results.json",
    "data/studies/nextfield-zone.json",
    "data/studies/zonetech-views.json",
    "data/studies/small-lock-*.json",
    "data/studies/small-automatic-*.json",
    "data/studies/small-components-*.json",
    "data/studies/small-hosted-*.json",
    "data/studies/small-alias-route.json",
    "data/studies/fangtuo-prior.json",
    "data/studies/fangtuo-month.json",
    "data/studies/devexp-sidebar.json",
    "data/studies/statcounter-prior.json",
    "data/studies/mldi-rates.json",
    "data/studies/mldi-prior.json",
    "data/studies/sjtu-rates.json",
    "data/studies/sjtu-prior.json",
    "data/studies/gentry-rates.json",
    "data/studies/gentry-prior.json",
    "data/studies/yifan-prior.json",
    "data/studies/yifan-months.json",
    "data/studies/statcounter-results.json",
    "data/studies/statcounter-projects.json",
    "data/studies/devexp-prior.json",
    "data/studies/cn-transfer.json",
    "data/studies/cn-backfill.json",
    "data/studies/cn-transfer-results.json",
    "data/studies/cn-followup.json",
    "data/studies/cn-followup-results.json",
    "data/studies/small-snapshot.json",
    "data/studies/playlist-lock.json",
    "data/studies/cn-verified.json",
    "data/studies/cn-verified-results.json",
    "data/studies/counter-signals.json",
    "data/studies/campus-scopes.json",
    "data/studies/cn-communities.json",
    "data/studies/recovery.json",
    "data/studies/counter-days.json",
    "data/studies/warehouse/snapshot=2026-12-11/part-*.parquet",
    "data/wiki/daily.json.gz",
    "data/wiki/sources.json",
    "web/*.js",
    "web/*.css",
    "web/*.html",
    "docs/*.md",
    "docs/traffic-watch-check-v40.html",
    "docs/traffic-watch-check-url.html",
    "docs/*.txt",
    "docs/images/*.jpg",
    ".github/**/*.yml",
    ".github/*.md",
    "live/.gitignore",
    "live/.openai/hosting.example.json",
    "live/README.md",
    "live/package.json",
    "live/package-lock.json",
    "live/wrangler.example.toml",
    "live/*.mjs",
    "live/drizzle/*.sql",
    *(
        f"data/china/{name}"
        for name in (
            "annual.csv",
            "annual.parquet",
            "holdouts.json",
            "indexes.json",
            "reports.json",
            "signals.json",
            "sources.json",
        )
    ),
    "live/scripts/*.mjs",
    "live/src/brand.svg",
    "live/src/social.jpg",
    "live/src/social-en.jpg",
    "live/src/blind.jpg",
    "live/src/blind-en.jpg",
    "live/src/stability.jpg",
    "live/src/stability-en.jpg",
    "live/src/quiz.jpg",
    "live/src/quiz-en.jpg",
    "live/scripts/*.py",
    "live/test/**/*.mjs",
    "live/test/fixtures/*.json",
    *(f"live/src/**/*.{ext}" for ext in ("js", "css", "html", "txt", "json")),
)
ROOT_FILES = (
    "server.json",
    ".editorconfig",
    ".gitattributes",
    ".gitignore",
    "CONTRIBUTING.md",
    "COPYRIGHT.md",
    "LICENSE",
    "SECURITY.md",
    "README.md",
    "README.en.md",
    "README.zh-CN.md",
    "config.toml",
    "package.json",
    "package-lock.json",
    "pyproject.toml",
    "requirements-dev.txt",
    "requirements-precision.txt",
    "requirements-annual.txt",
    "requirements.txt",
)
REPLAY = re.compile(r"series/[a-zA-Z0-9_.-]+-([a-f0-9]{16})\.json")


def safe_file(path: Path, root: Path) -> bool:
    return path.is_file() and path.resolve() == root.resolve() / path.relative_to(root)


def tracked_paths(root: Path) -> set[str] | None:
    # An extracted release has no repository. In a checkout also require every
    # source path to be tracked, even if local files match the allowed globs.
    if not (root / ".git").exists():
        return None
    result = subprocess.run(
        ["git", "ls-files", "-z", "--cached"], cwd=root, check=True, capture_output=True
    )
    return set(result.stdout.decode("utf-8").split("\0"))


def source_files(root: Path) -> dict[str, Path]:
    tracked = tracked_paths(root)
    return {
        path.relative_to(root).as_posix(): path
        for pattern in SOURCE_GLOBS
        for path in root.glob(pattern)
        if safe_file(path, root)
        and (tracked is None or path.relative_to(root).as_posix() in tracked)
        and path.name != "resume.md"
        and not any(part.startswith(".env") for part in path.relative_to(root).parts)
    }


def build(destination: Path, replay: Path) -> int:
    manifest_path = replay / "index.json"
    if not safe_file(manifest_path, replay):
        raise ValueError("Missing or indirect replay manifest. Run evaluate first.")
    manifest_data = manifest_path.read_bytes()
    manifest = json.loads(manifest_data)
    if manifest.get("schema_version") != 2:
        raise ValueError("Expected a v2 replay manifest. Run evaluate first.")
    files = {name: ROOT / name for name in ROOT_FILES}
    for name, path in files.items():
        if not safe_file(path, ROOT):
            raise ValueError(f"Missing or indirect distribution file: {name}")
    files.update(source_files(ROOT))
    for series in manifest["series"]:
        relative = series["file"]
        match = REPLAY.fullmatch(relative)
        if not match:
            raise ValueError(f"Invalid replay path {relative}")
        asset = replay / relative
        if not safe_file(asset, replay) or sha256(asset.read_bytes()).hexdigest()[:16] != match[1]:
            raise ValueError(f"Replay checksum mismatch for {relative}")
        files[f"web/data/{relative}"] = asset

    destination.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(
        dir=destination.parent, prefix=f".{destination.name}.", delete=False
    ) as temp:
        pending = Path(temp.name)
    try:
        with ZipFile(pending, "w", compression=ZIP_DEFLATED) as archive:
            for relative, source in sorted(files.items()):
                archive.write(source, f"traffic-watch/{relative}")
            archive.writestr("traffic-watch/web/data/index.json", manifest_data)
        with ZipFile(pending) as archive:
            if archive.testzip() is not None:
                raise OSError("ZIP integrity validation failed")
        pending.replace(destination)
    finally:
        pending.unlink(missing_ok=True)
    return len(files) + 1


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "destination", nargs="?", type=Path, default=ROOT / "dist/traffic-watch.zip"
    )
    parser.add_argument("--output-dir", type=Path, default=ROOT / "web" / "data")
    args = parser.parse_args()
    count = build(args.destination, args.output_dir)
    print(f"{args.destination} · {count} files verified")


if __name__ == "__main__":
    main()
