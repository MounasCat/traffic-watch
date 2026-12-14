"""Score time series and publish a consistent, versioned dashboard snapshot."""

import json
import re
from collections import defaultdict
from hashlib import sha256
from itertools import chain

import numpy as np
from threadpoolctl import threadpool_limits

from .config import Paths, Settings, wiki_snapshot
from .detector import FORECASTERS, Prediction, fit_bands
from .io import json_bytes, staged_file, write_json
from .metrics import evaluate_events, summarize
from .series import Series, load_nab, load_wiki, utc_string

SCHEMA_VERSION = 2
SOURCE_LABELS = {"wiki": "Wikimedia 访问量", "nab": "NAB 监控数据"}


def export_replay(
    series: Series, boundary: int, methods: dict[str, Prediction], paths: Paths
) -> dict:
    epochs = series.epochs
    tail = slice(boundary, None)
    descriptor = {
        "id": series.id,
        "title": series.title,
        "source": series.source,
        "start": utc_string(epochs[boundary]),
        "end": utc_string(epochs[-1]),
    }
    windows = [
        [utc_string(start), utc_string(end)]
        for start, end in series.windows
        if epochs[boundary] <= start <= end <= epochs[-1]
    ]
    payload = {
        **descriptor,
        "t": [utc_string(t) for t in epochs[tail]],
        "y": series.values[tail].round(4).tolist(),
        "windows": windows,
        "methods": {
            name: {
                "expected": method.expected[tail].round(4).tolist(),
                "bands": {
                    str(q): {
                        "lo": band.lower[tail].round(4).tolist(),
                        "hi": band.upper[tail].round(4).tolist(),
                        "alerts": np.flatnonzero(band.alerts[tail]).tolist(),
                    }
                    for q, band in method.bands.items()
                },
            }
            for name, method in methods.items()
        },
    }
    content = json_bytes(payload)
    filename = f"series/{series.id}-{sha256(content).hexdigest()[:16]}.json"
    path = paths.output / filename
    if not path.is_file():
        with staged_file(path) as temp:
            temp.write_bytes(content)
    return {**descriptor, "file": filename}


def read_etl(settings: Settings, paths: Paths):
    etl = json.loads((paths.processed / "etl.json").read_text(encoding="utf-8"))
    if etl.get("wiki_config") != wiki_snapshot(settings.wiki):
        raise ValueError("ETL output does not match current Wikimedia settings. Run etl first.")
    run_id = etl.get("run_id", "")
    if not re.fullmatch(r"[a-f0-9]{32}", run_id):
        raise ValueError("Invalid ETL artifact ID. Run etl first.")
    return etl, paths.processed / "artifacts" / run_id / "wiki_hourly.csv"


def evaluate_series(series_list, settings: Settings, paths: Paths, etl: dict) -> dict:
    policy = settings.evaluation
    unknown = sorted(set(policy.methods) - FORECASTERS.keys())
    if unknown:
        raise ValueError(f"Unknown evaluation methods: {', '.join(unknown)}")

    descriptors, seen, sources = [], set(), {}
    results, request_results = defaultdict(list), defaultdict(list)
    wiki_errors = {}
    counts = {
        "series": 0,
        "points": 0,
        "tested_points": 0,
        "duplicates": 0,
        "request_series_count": 0,
    }

    for series in series_list:
        if not re.fullmatch(r"[a-zA-Z0-9_.-]+", series.id) or series.id in seen:
            raise ValueError(f"Invalid or duplicate series ID: {series.id}")
        seen.add(series.id)
        try:
            boundary, methods = fit_bands(series.values, series.epochs, policy)
        except ValueError as error:
            raise ValueError(f"{series.id}: {error}") from error
        descriptors.append(export_replay(series, boundary, methods, paths))
        sources[series.source] = SOURCE_LABELS.get(series.source, series.source)
        if series.source == "wiki":
            observed = series.values[boundary:]
            total = float(observed.sum())
            wiki_errors[series.id] = {
                "points": len(observed),
                "views": total,
                "absolute_error": {
                    key: float(np.abs(pred.expected[boundary:] - observed).sum())
                    for key, pred in methods.items()
                },
            }
        if not series.benchmark:
            continue
        counts["series"] += 1
        counts["points"] += len(series.values)
        counts["tested_points"] += len(series.values) - boundary
        counts["duplicates"] += series.duplicates
        counts["request_series_count"] += int(series.request_metric)
        for method, prediction in methods.items():
            for quantile, band in prediction.bands.items():
                score = evaluate_events(series.epochs, band.alerts, series.windows, boundary)
                results[method, quantile].append(score)
                if series.request_metric:
                    request_results[method, quantile].append(score)

    if not descriptors:
        raise ValueError("No series to evaluate")
    benchmark = {
        **counts,
        "wiki_forecasts": wiki_errors,
        "nab_revision": settings.nab.revision,
        "nab_category": settings.nab.category,
        "operating_point": str(policy.operating_point),
        "default_method": policy.default_method,
        "split": {"fit": policy.fit_fraction, "calibration": policy.calibration_fraction},
        "methods": {key: FORECASTERS[key].label for key in policy.methods},
        "thresholds": [str(q) for q in policy.quantiles],
        "results": {
            key: {str(q): summarize(results[key, q]) for q in policy.quantiles}
            for key in policy.methods
        },
        "request_series": {
            key: {str(q): summarize(request_results[key, q]) for q in policy.quantiles}
            for key in policy.methods
        },
    }
    default_series = (
        settings.default_series if settings.default_series in seen else descriptors[0]["id"]
    )
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "etl": etl,
        "benchmark": benchmark,
        "series": descriptors,
        "sources": sources,
        "default_series": default_series,
    }
    write_json(paths.processed / "benchmark.json", benchmark)
    write_json(paths.output / "index.json", manifest)
    return benchmark


def run(settings: Settings, paths: Paths) -> dict:
    etl, csv_path = read_etl(settings, paths)
    series = chain(load_wiki(csv_path), load_nab(settings, paths))
    with threadpool_limits(limits=2):
        return evaluate_series(series, settings, paths, etl)


if __name__ == "__main__":
    import sys

    from .cli import main

    raise SystemExit(main([*sys.argv[1:], "evaluate"]))
