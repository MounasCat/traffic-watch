"""Build a queryable annual website snapshot and verify the JSON to Parquet round trip."""

import argparse
import json
import os
import shutil
import tempfile
from pathlib import Path

from pyspark.sql import SparkSession

from .cn_benchmark import signals_of
from .cn_sectors import category, validate
from .io import staged_file


def build(directory):
    os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
    rows = json.loads((directory / "reports.json").read_text())
    validate(rows)
    ranks = json.loads((directory / "signals.json").read_text())["ranks"]
    spark = (
        SparkSession.builder.master("local[2]")
        .appName("Traffic watch government reports")
        .config("spark.sql.shuffle.partitions", "4")
        .getOrCreate()
    )
    try:
        inputs = []
        for row in rows:
            rank, n, chrome, k = signals_of(row, ranks) if row["year"] == 2025 else [None] * 4
            inputs.append(
                {
                    **row,
                    "kind": row.get("kind", "portal"),
                    "sector": category(row),
                    "rank": float(rank) if rank else None,
                    "months": n,
                    "crux": chrome,
                    "cruxMonths": k,
                }
            )
        schema = "site string, year int, host string, name string, kind string, sector string, pv long, uv long, posts long, url string, sha256 string, rank double, months int, crux int, cruxMonths int"
        frame = spark.createDataFrame(inputs, schema)
        if frame.select("site", "year").distinct().count() != len(inputs):
            raise ValueError("Duplicate site/year")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "snapshot"
            frame.orderBy("site", "year").coalesce(1).write.parquet(str(path))
            restored = spark.read.parquet(str(path)).orderBy("site", "year").collect()
            if [r.asDict() for r in restored] != sorted(
                inputs, key=lambda r: (r["site"], r["year"])
            ):
                raise ValueError("Warehouse round trip failed")
            with staged_file(directory / "annual.parquet") as target:
                shutil.copyfile(next(path.glob("part-*.parquet")), target)
        print("Verified", len(rows), "annual records")
    finally:
        spark.stop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    build(parser.parse_args().directory)
