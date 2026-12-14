"""Command-line entry point for repeatable, isolated experiment runs."""

import argparse
import json
import sys
from pathlib import Path

from .config import DEFAULT_CONFIG, ROOT, Paths, read_settings


def main(argv=None):
    parser = argparse.ArgumentParser(prog="traffic-watch", description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="experiment TOML")
    parser.add_argument(
        "--data-dir", type=Path, default=Paths.data, help="cache and ETL work directory"
    )
    parser.add_argument(
        "--output-dir", type=Path, default=Paths.output, help="replay JSON directory"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fetch", help="cache the configured public files")
    commands.add_parser("etl", help="run PySpark on the cached Wikimedia files")
    commands.add_parser("evaluate", help="score NAB and publish replay data")
    commands.add_parser("run", help="fetch, process and evaluate")
    serve = commands.add_parser("serve", help="serve the dashboard and the selected replay output")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=3000)
    args = parser.parse_args(argv)
    paths = Paths(args.data_dir.resolve(), args.output_dir.resolve())
    try:
        if args.command == "serve":
            from .server import run_server

            run_server(args.host, args.port, ROOT / "web", paths.output)
            return 0

        settings = read_settings(args.config)
        if args.command in {"fetch", "run"}:
            from .sources import download_all

            download_all(settings, paths)
        if args.command in {"etl", "run"}:
            from .pipeline import run as run_etl

            print(json.dumps(run_etl(settings, paths), ensure_ascii=False, indent=2), flush=True)
        if args.command in {"evaluate", "run"}:
            from .evaluate import run as run_evaluation

            print(
                json.dumps(run_evaluation(settings, paths), ensure_ascii=False, indent=2),
                flush=True,
            )
    except (ValueError, OSError) as error:
        print(f"traffic-watch: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0
