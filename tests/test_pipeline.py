"""An offline Spark → evaluation → manifest test with a small source snapshot."""

import gzip
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from traffic_watch.config import Paths, read_settings
from traffic_watch.evaluate import run as run_evaluation
from traffic_watch.pipeline import run as run_etl
from traffic_watch.sources import nab_cache, wiki_api_files, wiki_dump_files


class PipelineTest(TestCase):
    def test_alternate_config_and_atomic_manifest(self):
        defaults = read_settings()
        wiki = replace(
            defaults.wiki, projects=("en",), start="2025010100", end="2025010519", dump_hours=(0, 6)
        )
        policy = replace(
            defaults.evaluation,
            methods=("fixed", "seasonal"),
            default_method="seasonal",
            quantiles=(0.91, 0.975),
            operating_point=0.975,
        )
        settings = replace(defaults, wiki=wiki, evaluation=policy)
        with TemporaryDirectory() as temp:
            root = Path(temp)
            paths = Paths(root / "work", root / "publish")
            _, data_file = next(wiki_api_files(wiki, paths))
            data_file.parent.mkdir(parents=True)
            items = [
                {"project": "en.wikipedia", "timestamp": hour, "views": 100 + i % 24}
                for i, hour in enumerate(wiki.hours())
            ]
            data_file.write_text(json.dumps({"items": items}), encoding="utf-8")
            for _, path in wiki_dump_files(wiki, paths):
                path.parent.mkdir(parents=True, exist_ok=True)
                with gzip.open(path, "wt") as stream:
                    stream.write("en Example 7 0\nfr Example 3 0\n")
            category_root = nab_cache(settings, paths)
            name = f"{settings.nab.category}/elb_request_count_fixture.csv"
            csv_path = category_root / name
            csv_path.parent.mkdir(parents=True)
            origin = datetime(2025, 1, 1, tzinfo=UTC)
            times = [(origin + timedelta(minutes=5 * i)).isoformat() for i in range(116)]
            values = [500 if 88 <= i <= 90 else 80 + i % 7 for i in range(len(times))]
            csv_path.write_text(
                "timestamp,value\n"
                + "".join(f"{stamp},{value}\n" for stamp, value in zip(times, values, strict=True)),
                encoding="utf-8",
            )
            labels = {name: [[times[86], times[92]]]}
            (category_root / "combined_windows.json").write_text(
                json.dumps(labels), encoding="utf-8"
            )

            etl = run_etl(settings, paths)
            self.assertEqual((etl["raw_rows"], etl["views"], etl["api_rows"]), (4, 20, 116))
            run_evaluation(settings, paths)
            index = paths.output / "index.json"
            manifest = json.loads(index.read_text(encoding="utf-8"))
            self.assertEqual(manifest["schema_version"], 2)
            self.assertEqual(manifest["default_series"], "wiki-en.wikipedia")
            self.assertEqual(list(manifest["benchmark"]["methods"]), ["fixed", "seasonal"])
            self.assertEqual(manifest["benchmark"]["operating_point"], "0.975")
            self.assertEqual(manifest["benchmark"]["results"]["fixed"]["0.975"]["events"], 1)
            for descriptor in manifest["series"]:
                self.assertTrue((paths.output / descriptor["file"]).is_file())

            broken_policy = replace(policy, methods=("unknown",))
            with self.assertRaisesRegex(ValueError, "Unknown evaluation methods"):
                run_evaluation(replace(settings, evaluation=broken_policy), paths)
            self.assertEqual(json.loads(index.read_text(encoding="utf-8")), manifest)
            with self.assertRaisesRegex(ValueError, "does not match"):
                run_evaluation(replace(settings, wiki=replace(wiki, dump_hours=(0,))), paths)
