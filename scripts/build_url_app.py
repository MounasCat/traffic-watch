"""Build a small deterministic Python zip application from the local sources."""

import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
# Only imports used by the collector and the models. No response cache,
# dashboard assets, counter data, virtual environment or API tokens.
MODULES = (
    "__init__",
    "cn_campus",
    "cn_reports",
    "cold_activity",
    "cold_cadence",
    "cold_combined",
    "cold_inventory",
    "cold_links",
    "cold_product",
    "cold_reference",
    "cold_start",
    "io",
    "public_information",
    "signal_sources",
    "sitemap_month",
    "sitemap_scope",
    "small_capacity",
    "small_public",
    "small_site",
    "small_snapshot",
    "small_v36",
    "url_only",
)
ENTRY = b"""import sys

if sys.version_info < (3, 12):
    raise SystemExit("Use Python 3.12 or later.")
try:
    from traffic_watch.url_only import main
except ModuleNotFoundError as exc:
    if exc.name not in {"lxml", "numpy"}:
        raise
    raise SystemExit("Install dependencies with python -m pip install numpy lxml") from None

main()
"""


def build(path):
    if path.suffix != ".pyz":
        raise ValueError("Choose a .pyz output file")
    inputs = {f"traffic_watch/{name}.py": ROOT / "traffic_watch" / f"{name}.py" for name in MODULES}
    for table in ("cold-reference.tsv", "cold-cadence.json", "cold-link-reference.json"):
        inputs[f"traffic_watch/model/{table}"] = ROOT / "data/studies" / table
    for name in (
        "LICENSE",
        "COPYRIGHT.md",
        "docs/data-sources.md",
        "docs/v37-protocol.md",
        "docs/v38-protocol.md",
        "docs/v39-protocol.md",
        "docs/v40-protocol.md",
        "docs/v40-homepage.md",
        "docs/v41-protocol.md",
    ):
        inputs[name] = ROOT / name
    if any(source.is_symlink() or not source.is_file() for source in inputs.values()):
        raise ValueError("Unexpected source or reference")
    path.parent.mkdir(parents=True, exist_ok=True)
    # Fixed timestamps and sorted paths give stable bytes on the same toolchain.
    with ZipFile(path, "w") as archive:
        archive.writestr(ZipInfo("__main__.py"), ENTRY, compress_type=ZIP_DEFLATED)
        for name, source in sorted(inputs.items()):
            archive.writestr(ZipInfo(name), source.read_bytes(), compress_type=ZIP_DEFLATED)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "output", type=Path, nargs="?", default=ROOT / "dist/traffic-watch-url-v41.pyz"
    )
    target = parser.parse_args().output
    build(target)
    print(target, target.stat().st_size, "bytes")
