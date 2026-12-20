"""Replay matched algorithms and separate local-reference and no-reference results."""

from collections import Counter
from statistics import median

import numpy as np
from threadpoolctl import threadpool_limits

from .cn_common import score
from .cn_transfer import regional_uncertainty
from .domestic import host, portal_study
from .io import write_json
from .peer_calibration import local_references, statistics, trial
from .precision_cases import tasks
from .precision_models import simple
from .precision_sources import FEED
from .pv_ensemble import paired_interval
from .signal_sources import PUBLIC, ROOT, STUDIES, load


def compare(task, saved):
    if saved["inputs"] != task.fingerprint():
        raise ValueError("Cached predictions do not match the fold inputs")
    methods = simple(task) | saved["predictions"]
    n = len(task.rows)
    if any(
        len(values) != n or any(not isinstance(v, int) or v < 1 for v in values)
        for values in methods.values()
    ):
        raise ValueError("Incomplete saved predictions")
    # A fixed three-way median avoids tuning weights on the held-out results.
    methods["ensemble"] = [
        median(methods[k][i] for k in ("robust", "cat", "icl")) for i in range(n)
    ]
    records = []
    for i, row in enumerate(task.rows):
        if not row["eligible"]:
            continue
        records.append(
            {
                **{
                    k: row[k]
                    for k in ("series_id", "pv", "base", "site", "group", "host", "path")
                    if k in row
                },
                **{k: v[i] for k, v in methods.items()},
            }
        )
    names = ["base", *methods]
    actual = np.array([r["pv"] for r in records])
    preds = {k: np.array([r[k] for r in records]) for k in names}
    metrics = {k: score(actual, v) for k, v in preds.items()}
    for key, pred in preds.items():
        # Inclusive ties at exactly 2x matter for small integer counters.
        metrics[key]["within2"] = round(
            float(np.mean((2 * pred >= actual) & (pred <= 2 * actual))), 4
        )
    if task.name == "cn":
        ci = regional_uncertainty(records, names)["ratioCI"]
    else:
        errors = {k: np.abs(np.log(v / actual)) for k, v in preds.items()}
        ci = {k: paired_interval(errors["base"], v) for k, v in errors.items() if k != "base"}
    return dict(methods=metrics, ci=ci, rows=records)


def extend(rows, checks):
    directory = load(STUDIES / "precision-inputs.json")["directory"]
    base = load(ROOT / "data/china/reports.json")
    supplement = load(PUBLIC / "cn-supplement.json")
    # Only the original cohort supplies outcomes for inference. The later field
    # checks may exclude a candidate but are never used to train the model.
    measured = {host(r) for r in base + supplement}
    codes = {r["site"][:6] for r in base + supplement if r["kind"] == "portal"}
    original = load(PUBLIC / "domestic.json")
    codes.update(
        code.ljust(6, "0")
        for key, code in load(STUDIES / "directory.json")["portals"].items()
        if key in original["forecasts"]
    )
    portals = {
        k: v
        for k, v in directory["portals"].items()
        if k not in measured and v.ljust(6, "0") not in codes
    }
    # An administrative name may appear under two different hosts.
    counts = Counter(portals.values())
    portals = {k: v for k, v in portals.items() if counts[v] == 1}
    network = load(STUDIES / "features.json")["cn"]
    candidates, _, _, n = portal_study(base, network, directory | {"portals": portals})
    for key, f in candidates.items():
        item = dict(site=portals[key].ljust(10, "0"), host=key, base=f["estimate"])
        correction = local_references(item, rows, checks)
        if correction:
            f.update(correction)
            f["calibration"] = f.pop("n")
            f["check"] = "fixed"
    return dict(catalog=directory["catalog"], forecasts=candidates, candidates=n)


def main():
    saved = load(STUDIES / "precision-models.json")
    cases = tasks()
    with threadpool_limits(limits=1):
        results = {task.name: compare(task, saved[task.name]) for task in cases}
        cn = cases[0].rows
        for name, strict in [("near", False), ("fixed", True)]:
            rows = trial(cn, strict=strict)
            results[name] = dict(**statistics(rows), rows=rows)
        extension = extend(cn, results["fixed"]["rows"])
    for key, result in results.items():
        print(key, {k: [v["median"], v["p90"], v["within2"]] for k, v in result["methods"].items()})
    print(
        "directory",
        len(extension["catalog"]),
        len(extension["forecasts"]),
        [k for k, r in extension["forecasts"].items() if "peers" in r],
    )
    write_json(STUDIES / "precision-results.json", results)
    write_json(PUBLIC / "portal-extension.json", extension)
    write_json(PUBLIC / "precision.json", compact(results))
    feed = load(STUDIES / "counter-days.json")
    write_json(
        PUBLIC / "counter-snapshot.json",
        dict(days=feed["days"], sites={r["host"]: [r["code"], r["days"]] for r in feed["rows"]}),
    )


def compact(results):
    sources = {
        host(row): row["url"]
        for row in load(ROOT / "data/china/reports.json")
        if row["year"] == 2025
    }
    compact = {}
    for name, result in results.items():
        records = result["rows"]
        fields = list(result["methods"])
        if name == "cz":
            links = [FEED.format(row["series_id"]) + "rss/" for row in records]
        elif name == "fr":
            links = ["https://www.acpm.fr" + row["path"] for row in records]
        else:
            links = [sources[row["series_id"]] for row in records]
        compact[name] = dict(
            methods=result["methods"],
            ci=result["paired"]["ratioCI"] if "paired" in result else result["ci"],
            fields=fields,
            sources=links,
            rows=[
                [
                    r.get("host", r["series_id"]).removeprefix("www."),
                    r["pv"],
                    *[r[k] for k in fields],
                    len(r.get("peers", [])),
                    r.get("group", ""),
                ]
                for r in records
            ],
        )
    groups = {}
    for group in sorted({r["group"] for r in results["cz"]["rows"]}):
        rows = [r for r in results["cz"]["rows"] if r["group"] == group]
        y = np.array([r["pv"] for r in rows])
        groups[group] = {
            k: score(y, np.array([r[k] for r in rows]))["median"] for k in ("base", "cat")
        } | {"n": len(y)}
    compact["cz"]["industries"] = groups
    return compact


if __name__ == "__main__":
    main()
