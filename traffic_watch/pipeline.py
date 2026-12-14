"""PySpark validation, aggregation and versioned ETL artifacts."""

import csv
import os
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from .config import Paths, Settings, Wikimedia, wiki_snapshot
from .io import write_json
from .sources import wiki_api_files, wiki_dump_files


def expected_buckets(wiki: Wikimedia) -> set[tuple[str, str]]:
    return {(f"{project}.wikipedia", hour) for project in wiki.projects for hour in wiki.hours()}


def validate_buckets(rows, wiki: Wikimedia) -> None:
    expected = expected_buckets(wiki)
    actual = {(row.project, row.timestamp) for row in rows}
    if (
        actual != expected
        or len(rows) != len(actual)
        or any(row.views is None or row.views < 0 for row in rows)
    ):
        raise ValueError(
            "Wikimedia API rows contain missing, duplicate, unexpected or invalid hourly buckets"
        )


def read_api(spark: SparkSession, wiki: Wikimedia, inputs: list[Path], destination: Path) -> int:
    rows = (
        spark.read.option("multiline", True)
        .json([str(path) for path in inputs])
        .select(F.explode("items").alias("item"))
        .select("item.project", "item.timestamp", "item.views")
        .orderBy("project", "timestamp")
        .collect()
    )
    validate_buckets(rows, wiki)
    with destination.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("project", "timestamp", "views"))
        writer.writerows(rows)
    return len(rows)


def aggregate_dumps(
    spark: SparkSession, inputs: list[Path], destination: Path
) -> tuple[DataFrame, float]:
    started = time.perf_counter()
    tokens = F.split(F.col("value"), " ", 4)
    count = F.get(tokens, 2).try_cast("long")
    source = spark.read.text([str(path) for path in inputs]).select(
        F.regexp_extract(F.input_file_name(), r"pageviews-(\d{8}-\d{6})\.gz$", 1).alias("hour"),
        F.get(tokens, 0).alias("project_code"),
        F.when(count >= 0, count).alias("views"),
    )
    result = source.groupBy("hour", "project_code").agg(
        F.count("*").alias("raw_rows"),
        F.count("views").alias("valid_rows"),
        F.sum("views").alias("views"),
    )
    result.write.partitionBy("hour").parquet(str(destination))
    elapsed = round(time.perf_counter() - started, 2)
    return spark.read.parquet(str(destination)), elapsed


def run(settings: Settings, paths: Paths) -> dict:
    wiki = settings.wiki
    api_inputs = [path for _, path in wiki_api_files(wiki, paths)]
    dumps = [path for _, path in wiki_dump_files(wiki, paths)]
    for path in [*api_inputs, *dumps]:
        if not path.is_file():
            raise FileNotFoundError(f"{path}. Run fetch first.")
    master = os.environ.get("TRAFFIC_SPARK_MASTER", settings.spark.master)
    if master.startswith("local"):
        os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
    spark = (
        SparkSession.builder.appName("Traffic Watch Wikimedia ETL")
        .master(master)
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", str(settings.spark.shuffle_partitions))
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    try:
        artifacts = paths.processed / "artifacts"
        artifacts.mkdir(parents=True, exist_ok=True)
        run_id = uuid4().hex
        with TemporaryDirectory(dir=artifacts, prefix=".etl-") as temp:
            stage = Path(temp) / run_id
            stage.mkdir()
            api_rows = read_api(spark, wiki, api_inputs, stage / "wiki_hourly.csv")
            rows, elapsed = aggregate_dumps(spark, dumps, stage / "wiki_dump_aggregates.parquet")
            totals = (
                rows.agg(
                    F.sum("raw_rows").alias("raw_rows"),
                    F.sum("valid_rows").alias("valid_rows"),
                    F.sum("views").alias("views"),
                    F.countDistinct("hour").alias("hours"),
                    F.countDistinct("project_code").alias("project_codes"),
                    F.count("*").alias("aggregate_rows"),
                )
                .first()
                .asDict()
            )
            if totals["hours"] != len(dumps) or rows.where(F.col("hour") == "").take(1):
                raise ValueError("Unexpected or missing hourly dump buckets")
            if totals["raw_rows"] != totals["valid_rows"]:
                raise ValueError(
                    f"Found {totals['raw_rows'] - totals['valid_rows']} malformed pageview rows"
                )
            top = rows.groupBy("project_code").agg(F.sum("views").alias("views"))
            metrics = {
                **totals,
                "input_bytes": sum(path.stat().st_size for path in dumps),
                "elapsed_seconds": elapsed,
                "api_rows": api_rows,
                "api_projects": len(wiki.projects),
                "files": [path.name for path in dumps],
                "spark_version": spark.version,
                "master": spark.sparkContext.master,
                "top_projects": [
                    r.asDict() for r in top.orderBy(F.desc("views"), "project_code").take(10)
                ],
                "wiki_config": wiki_snapshot(wiki),
                "run_id": run_id,
            }
            stage.rename(artifacts / run_id)
            write_json(paths.processed / "etl.json", metrics)
            return metrics
    finally:
        spark.stop()


if __name__ == "__main__":
    import sys

    from .cli import main

    raise SystemExit(main([*sys.argv[1:], "etl"]))
