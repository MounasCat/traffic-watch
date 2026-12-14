"""Normalize source-specific records to the evaluator's series interface."""

import csv
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from .config import Paths, Settings
from .sources import nab_members


@dataclass(frozen=True)
class Series:
    id: str
    title: str
    source: str
    epochs: np.ndarray
    values: np.ndarray
    windows: tuple[tuple[int, int], ...] = ()
    benchmark: bool = False
    request_metric: bool = False
    duplicates: int = 0


def utc_epoch(value: str) -> int:
    timestamp = datetime.fromisoformat(value)
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=UTC)
    return int(timestamp.timestamp())


def utc_string(value: int) -> str:
    return datetime.fromtimestamp(value, UTC).isoformat().replace("+00:00", "Z")


def load_wiki(csv_path: Path):
    projects = {}
    with csv_path.open(newline="", encoding="utf-8") as source:
        for row in csv.DictReader(source):
            stamp = datetime.strptime(row["timestamp"], "%Y%m%d%H").replace(tzinfo=UTC)
            projects.setdefault(row["project"], []).append(
                (int(stamp.timestamp()), int(row["views"]))
            )
    for name, observations in sorted(projects.items()):
        epochs, values = (np.asarray(column) for column in zip(*observations, strict=True))
        yield Series(f"wiki-{name}", name, "wiki", epochs, values)


def metric_name(key: str, request_metric: bool) -> str:
    if request_metric:
        return "AWS 负载均衡请求量" if key.startswith("elb_request_count") else key
    friendly = {
        "ec2_cpu_utilization": "EC2 CPU 使用率",
        "ec2_disk_write_bytes": "EC2 磁盘写入",
        "ec2_network_in": "EC2 网络流入",
        "rds_cpu_utilization": "RDS CPU 使用率",
    }
    prefix, _, suffix = key.rpartition("_")
    return f"{friendly.get(prefix, prefix)} · {suffix}" if prefix else key


def load_nab(settings: Settings, paths: Paths):
    for _, path, labels in nab_members(settings, paths):
        with path.open(newline="", encoding="utf-8") as source:
            rows = list(csv.DictReader(source))
        values = {utc_epoch(row["timestamp"]): float(row["value"]) for row in rows}
        epochs = sorted(values)
        windows = tuple((utc_epoch(start), utc_epoch(end)) for start, end in labels)
        if any(start > end for start, end in windows):
            raise ValueError(f"Invalid NAB anomaly window in {path.name}")
        request_metric = path.stem.startswith(settings.nab.request_prefix)
        yield Series(
            f"nab-{path.stem}",
            metric_name(path.stem, request_metric),
            "nab",
            np.asarray(epochs),
            np.array([values[stamp] for stamp in epochs]),
            windows,
            benchmark=True,
            request_metric=request_metric,
            duplicates=len(rows) - len(values),
        )
