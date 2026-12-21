"""Domestic site studies. Keep forum, annual and historical PV targets disjoint."""

import argparse
import csv
import re
from collections import defaultdict
from math import copysign, exp, log, sqrt
from statistics import median

import numpy as np
from sklearn.linear_model import Ridge

from .community_sources import INPUT, validate
from .io import write_json
from .pv_ensemble import paired_interval
from .reach import score
from .signal_sources import PUBLIC, STUDIES, load


def metrics(rows):
    actual = np.log([r["actual"] for r in rows])
    old, new = [abs(actual - np.log([r[key] for r in rows])) for key in ("baseline", "estimate")]
    return dict(
        count=len(rows),
        baseline=score(old),
        current=score(new),
        wins=int(np.sum(new < old)),
        ratio95=paired_interval(old, new),
    )


def forum_predictions(rows, target):
    """One forum per outer fold. Neither sector nor observed traffic enters X."""
    validate(rows)
    if target not in ("views", "active", "prior"):
        raise ValueError("Unknown counter")
    views = target != "active"
    if target == "prior":
        rows = [dict(r, counts=r["prior"]) for r in rows if r.get("prior")]
        target = "views"
    subset = [r for r in rows if r["group"] != "campus" and target in r["counts"]]
    counts = [r["counts"] for r in subset]
    fields = ("visible", "followups") if views else ("posts", "users")
    x = np.log1p([[c[key] for key in fields] for c in counts])
    size = np.array([c["visible" if views else "topics"] for c in counts])
    y = np.array([c[target] for c in counts])
    if np.any(size <= 0) or np.any(y <= 0):
        raise ValueError("Positive denominator and target required")
    out = []
    for i, r in enumerate(subset):
        train = np.arange(len(y)) != i
        rule = Ridge(alpha=3).fit(x[train], np.log(y[train]))
        pred = exp(rule.predict(x[[i]])[0])
        baseline = size[i] * median(y[train] / size[train])
        out.append(
            dict(
                visible=counts[i]["visible"],
                followups=counts[i]["followups"],
                host=r["host"],
                group=r["group"],
                name=r["name"],
                actual=int(y[i]),
                baseline=float(baseline),
                estimate=pred,
                url=r["sources"][1 if views else 0]["url"],
            )
        )
    return out


def paired_forums(rows):
    """Correct the difference in exposure time, holding out the whole target site.

    Both cohorts are read at the same cutoff. This is not a forward forecast.
    """
    validate(rows)
    sites = [r for r in rows if r["group"] != "campus" and r.get("prior")]
    if len(sites) < 3:
        raise ValueError("Insufficient paired forums")

    def per_topic(c):
        if min(c["views"], c["visible"]) <= 0:
            raise ValueError("Positive topic counts required")
        return c["views"] / c["visible"]

    shifts = [log(per_topic(r["counts"]) / per_topic(r["prior"])) for r in sites]
    trials = []
    for i, r in enumerate(sites):
        current = r["counts"]
        prev = r["prior"]
        baseline = current["visible"] * per_topic(prev)
        factor = exp(median(shifts[:i] + shifts[i + 1 :]))
        trials.append(
            dict(
                name=r["name"],
                host=r["host"],
                group=r["group"],
                actual=current["views"],
                visible=current["visible"],
                oldCount=prev["visible"],
                oldViews=prev["views"],
                baseline=baseline,
                estimate=baseline * factor,
                factor=factor,
                url=r["sources"][1]["url"],
            )
        )
    return trials


def campus_series(rows):
    for r in rows:
        match = re.fullmatch(r"([1-9]\d*)(人?次)", r["value"])
        if (
            not match
            or r.get("joint")
            or not r["period"].endswith(" 学年")
            or r["metric"]
            not in {"访问量", "主页浏览量", "首页信息浏览量", "信息浏览量", "浏览量", "日均访问量"}
        ):
            continue
        unit = match[2]
        key = (r["name"], r["host"], r["scope"], r["metric"], unit)
        yield key, r["year"], int(match[1]), r


def december_series(rows):
    for r in rows:
        if (
            r["metric"] != "日均 PV"
            or r["host"] not in {"ifeng.com", "3g.ifeng.com", "v.ifeng.com"}
            or not re.fullmatch(r"\d{4} 年 12 月", r["period"])
        ):
            continue
        if not re.fullmatch(r"\d+万", r["value"]):
            raise ValueError("Unknown PV unit")
        key = (r["name"], r["host"], r["scope"], r["kind"], "PV")
        yield key, int(r["period"][:4]), int(r["value"][:-1]) * 10000, r


def smooth_school(past, last):
    # Leave modest changes alone. Shrink only the excess over a 1.2x change.
    shift = log(past / last)
    excess = max(abs(shift) - log(1.2), 0)
    return last * exp(copysign(0.25 * excess, shift))


def replay(observations, commercial=False):
    series = defaultdict(dict)
    for key, year, value, source in observations:
        if year in series[key]:
            raise ValueError("Duplicate target")
        series[key][year] = (value, source)
    rows = []
    for key, points in series.items():
        for year in sorted(points):
            if not all(year - j in points for j in (1, 2)):
                continue
            past = points[year - 2][0]
            last = points[year - 1][0]
            # Dampen commercial growth. Smooth noisy school years on the log scale.
            prediction = last * sqrt(last / past) if commercial else smooth_school(past, last)
            actual, r = points[year]
            rows.append(
                dict(
                    name=key[0] + " · " + key[2],
                    host=key[1],
                    unit=key[-1],
                    metric=r["metric"],
                    period=r["period"],
                    year=year,
                    previous=past,
                    baseline=last,
                    estimate=prediction,
                    actual=actual,
                    url=r["url"] + (f"#page={r['page']}" if r.get("page") else ""),
                )
            )
    return rows


def export_cases(trials, path):
    groups = {"business": "企业产品", "community": "普通社区"}
    labels = {
        "views": "新主题单窗口",
        "prior": "较早主题单窗口",
        "paired": "双窗口校正",
        "active": "活跃账号",
        "campus": "高校学年",
        "december": "凤凰网历史",
    }
    periods = {
        "prior": "2026-10-22 至 11-20 发帖",
        "active": "采集时近30天",
        "views": "2026-11-21 至 12-20 发帖",
        "paired": "2026-11-21 至 12-20 发帖",
    }
    with path.open("w", encoding="utf-8-sig", newline="") as out:
        w = csv.writer(out)
        w.writerow(
            [
                "回测",
                "类别",
                "网站与范围",
                "主机",
                "统计期",
                "指标",
                "单位",
                "公开值",
                "基准",
                "估算",
                "基准误差倍数",
                "估算误差倍数",
                "来源（社区实时页会变化）",
            ]
        )
        for k, rows in trials.items():
            for r in rows:
                a = r["actual"]
                b = r["baseline"]
                p = r["estimate"]
                w.writerow(
                    [
                        labels[k],
                        groups.get(r.get("group"), labels[k]),
                        r["name"],
                        r["host"],
                        r.get("period", periods.get(k)),
                        r.get(
                            "metric",
                            "活跃账号"
                            if k == "active"
                            else "样本主题累计浏览（截至北京时间12月22日采集时）",
                        ),
                        r.get("unit", "账号" if k == "active" else "次"),
                        a,
                        round(b, 3),
                        round(p, 3),
                        round(max(a / b, b / a), 5),
                        round(max(a / p, p / a), 5),
                        r["url"],
                    ]
                )


def run(output=None):
    forums = load(INPUT)
    campus = load(PUBLIC / "cn-campus.json") + load(STUDIES / "campus-scopes.json")
    trials = {
        "views": forum_predictions(forums, "views"),
        "paired": paired_forums(forums),
        "active": forum_predictions(forums, "active"),
        "prior": forum_predictions(forums, "prior"),
        "campus": replay(campus_series(campus)),
        "december": replay(december_series(load(PUBLIC / "disclosures.json")), True),
    }
    checks = {k: metrics(v) for k, v in trials.items()}
    for group in ("business", "community"):
        checks[group] = metrics([r for r in trials["views"] if r["group"] == group])
    # Multiple school years / channels are dependent. Do not show a row bootstrap for them.
    for key in ("campus", "december"):
        del checks[key]["ratio95"]
    sites = [
        dict(host=r["host"], name=r["name"], base=r["base"], group=r["group"], **r["counts"])
        for r in forums
    ]
    result = dict(checks=checks, trials=trials, sites=sites)

    write_json(PUBLIC / "cn-sites.json", result)
    if output:
        export_cases(trials, output)
    for k, v in checks.items():
        print(k, v)


if __name__ == "__main__":
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path)
    run(parser.parse_args().csv)
