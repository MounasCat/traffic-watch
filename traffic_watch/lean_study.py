"""Audit the frozen URL estimator. Archived months and vendor panels are evaluation only."""

import argparse
import csv
from pathlib import Path
from statistics import mean

import numpy as np
from sklearn.model_selection import KFold
from threadpoolctl import threadpool_limits

from . import lean, monthly, provider_study
from .io import staged_file, write_json
from .lean_archive import load_rows
from .provider_study import metrics
from .reach import SEED, linear
from .sector_study import independent
from .signal_sources import PUBLIC, STUDIES, load

RESULTS = STUDIES / "lean-results.json"


def records(sites, y, t):
    rows = monthly.records([s.domain for s in sites], y, t[:, 5], t[:, :5])
    for r, site, result in zip(rows, sites, t, strict=True):
        updated, global_only, point, low, high, unusual = result[6:]
        supported = bool(r["near"] or global_only)
        visible = supported and np.ceil(np.exp(high)) <= 100 * np.floor(np.exp(low))
        r.update(
            source=site.source,
            updated=bool(updated),
            atypical=bool(unusual),
            route="global"
            if global_only
            else "compact"
            if updated
            else "regional"
            if r["near"]
            else "none",
            displayed=bool(visible),
            page=float(np.exp(point)) if visible else None,
            oldPage=float(np.exp(point) if global_only else r["baseline"]) if visible else None,
            pageLow=float(np.exp(low)) if visible else None,
            pageHigh=float(np.exp(high)) if visible else None,
        )
    return rows


def report(rows, page=False):
    # Hide known-site identity during evaluation, as if this were an unfamiliar URL.
    a, b, c, d = (
        ("oldPage", "page", "pageLow", "pageHigh")
        if page
        else ("baseline", "estimate", "low", "high")
    )
    selected = [r for r in rows if not page or r["displayed"]]
    y = np.log([r["actual"] for r in selected])
    values = np.log([[r[b], r[c], r[d]] for r in selected])
    trial = np.column_stack(
        (
            values,
            [r["near"] for r in selected],
            [r["fold"] for r in selected],
            np.log([r[a] for r in selected]),
            [r["updated"] for r in selected],
        )
    )
    old, new = abs(trial[:, 5] - y), abs(trial[:, 0] - y)
    hit, prev = new < np.log(1.8), old < np.log(1.8)
    return dict(
        **monthly.report(y, trial),
        total=len(rows),
        gained=int((hit & ~prev).sum()),
        lost=int((~hit & prev).sum()),
        previousWorst=round(float(np.exp(old.max())), 4),
    )


def historical(rows, archive):
    """Hold November's site-excluded values fixed, without seeing the older PV."""
    fixed = {r["domain"]: r for r in rows}
    seen = set()
    buckets = {}
    for r in archive:
        month, h = r["month"], r["domain"]
        if (month, h) in seen or h not in fixed or month >= "2026-11" or r["pv"] <= 0:
            raise ValueError("Invalid historical match")
        seen.add((month, h))
        pair = fixed[h] | {"actual": r["pv"]}
        buckets.setdefault(month, []).append(pair)
        if r["verified"]:
            buckets.setdefault(month + "-verified", []).append(pair)
    return {
        key: dict(all=report(group), page=report(group, True)) for key, group in buckets.items()
    }


def paired(rows):
    records, _ = provider_study.panels(provider_study.join(load(provider_study.DATA)))
    vendor = {r["host"]: r for r in records if r["provider"] == "Semrush"}
    for r in rows:
        if r["domain"] in vendor:
            v = vendor[r["domain"]]
            if v["actual"] != r["actual"] or not np.isclose(
                v["project"], r["baseline"], rtol=1e-10
            ):
                raise ValueError("Provider reference changed")
            r.update(
                panel=v["group"], vendor=v["estimated"], link=v["url"], adjusted=v["corrected"]
            )

    def calculate(group, page):
        selected = [r for r in rows if r.get("panel") in group]
        have = [r for r in selected if r["vendor"] is not None]
        valid = [r for r in have if not page or r["displayed"]]
        before, current = ("oldPage", "page") if page else ("baseline", "estimate")
        y = np.array([r["actual"] for r in valid])
        p = np.array([r[current] for r in valid])
        q = np.array([r["vendor"] for r in valid])
        out = dict(
            sample=len(selected),
            available=len(have),
            ours=sum(r["displayed"] or not page for r in selected),
            vendor=metrics(y, q),
            baseline=metrics(y, [r[before] for r in valid]),
            current=metrics(y, p),
            blend=metrics(y, np.sqrt(p * q)),
            wins=int((abs(np.log(p / y)) < abs(np.log(q / y))).sum()),
        )
        if all(r["adjusted"] for r in valid):
            out["adjusted"] = metrics(y, [r["adjusted"] for r in valid])
        return out

    return {
        name: dict(all=calculate(keys, False), page=calculate(keys, True))
        for name, keys in (
            ("pilot", ["pilot"]),
            ("validation", ["validation"]),
            ("both", ["pilot", "validation"]),
        )
    }


def depth(sites, x, y, trial):
    """Change the regression target only, leaving the unsupported path untouched."""
    visits = {
        r["domains"][0]: r["visits"]
        for r in independent(load(STUDIES / "sectors.json")["fr"]["rows"])
        if len(r["domains"]) == 1
    }
    v = np.log([visits[s.domain] for s in sites])
    a = lean.design(x)
    pred = trial[:, 0].copy()
    for train, test in KFold(5, shuffle=True, random_state=SEED).split(x):
        ids = test[trial[test, 6].astype(bool)]
        n, d = [linear(a[ids], lean.coefficients(a[train], target[train])) for target in (v, y - v)]
        pred[ids] = n + np.maximum(d, 0)
    return {
        k: metrics(np.exp(y), np.exp(p))
        for k, p in dict(direct=trial[:, 0], split=pred, blend=(pred + trial[:, 0]) / 2).items()
    }


def export(path, rows, archive):
    """Display rounded values but compute errors and hits from the full precision estimates."""
    fixed = {r["domain"]: r for r in rows}
    routes = {"global": "全球榜", "regional": "地区榜", "compact": "新版", "none": "超出范围"}
    panels = {"pilot": "探索组", "validation": "复核组"}

    def output(r, month, scope, pv):
        def error(key):
            p = r.get(key)
            return max(p / pv, pv / p) if p else None

        def values(key):
            e = error(key)
            return [round(r[key], 4), round(e, 5), "是" if e < 1.8 else "否"] if e else ["", "", ""]

        page = [int(r["pageLow"]), int(np.ceil(r["pageHigh"]))] if r["displayed"] else ["", ""]
        source = r["source"]
        return [
            month,
            scope,
            r["domain"],
            pv,
            r["fold"],
            routes[r["route"]],
            "是" if r["displayed"] else "否",
            *values("oldPage"),
            *values("page"),
            *page,
            *values("baseline"),
            *values("estimate"),
            panels.get(r.get("panel"), ""),
            *values("vendor"),
            *values("adjusted"),
            r.get("link", ""),
            source,
        ]

    with staged_file(path) as tmp, tmp.open("w", encoding="utf-8-sig", newline="") as f:
        out = csv.writer(f)

        def columns(label):
            return [label + " PV", label + "误差倍数", label + "低于1.8倍"]

        out.writerow(
            [
                "核对月",
                "域名依据",
                "域名",
                "实测PV",
                "留出折",
                "11月模型",
                "网页可估",
                *columns("网页旧版"),
                *columns("网页新版"),
                "网页区间下界",
                "网页区间上界",
                *columns("强制评分旧版"),
                *columns("强制评分新版"),
                "对照分组",
                *columns("Semrush推算"),
                *columns("Semrush探索组校准后"),
                "Semrush报告",
                "ACPM品牌页",
            ]
        )
        for r in rows:
            out.writerow(output(r, "2026-11", "当月单域名", r["actual"]))
        for a in archive:
            # Remove November vendor values before evaluating a different calendar month.
            r = {
                k: v
                for k, v in fixed[a["domain"]].items()
                if k not in ("vendor", "link", "panel", "adjusted")
            }
            out.writerow(
                output(
                    r, a["month"], "同期单域名" if a["verified"] else "借用11月域名声明", a["pv"]
                )
            )


def learning_curve(sites, x, y, primary):
    """Thin only each outer training fold. Every fraction re-estimates support and CV+."""
    curve = {}
    for seed in (SEED, 7, 17, 2024, 2026):
        full = primary if seed == SEED else lean.compare(x, y, seed)
        samples = {}
        for quarter in (4, 3, 2, 1):
            t = full.copy() if quarter == 4 else np.full_like(full, np.nan)
            sizes = []
            for fold, (train, test) in enumerate(
                KFold(5, shuffle=True, random_state=seed).split(x), 1
            ):
                n = len(train) * quarter // 4
                sizes.append(n)
                if quarter == 4:
                    continue
                # Each smaller sample is nested in the larger one. The held-out
                # domain is never a candidate. Restore the original training order.
                order = np.random.default_rng([seed, fold]).permutation(train)
                chosen = np.sort(order[:n])
                t[test] = lean.evaluate(x[chosen], y[chosen], x[test], seed + fold, fold)
            if not np.all(np.isfinite(t)) or not np.array_equal(full[:, 4], t[:, 4]):
                raise ValueError("Incomplete or mismatched outer folds")
            rows = records(sites, y, t)
            samples[str(quarter * 25)] = dict(
                sizes=sizes, all=report(rows), page=report(rows, True)
            )
        curve[str(seed)] = samples
    return curve


def summarize_curve(curve):
    """Averages across repeated splits of the same cohort, never pooled observations."""
    table = []
    for percent in ("100", "75", "50", "25"):
        results = [r[percent] for r in curve.values()]
        sizes = [n for r in results for n in r["sizes"]]
        table.append(
            dict(
                min=min(sizes),
                max=max(sizes),
                baseline=mean(r["all"]["target"]["baseline"] for r in results),
                current=mean(r["all"]["target"]["hits"] for r in results),
                median=round(mean(r["all"]["current"]["median"] for r in results), 4),
                page=mean(r["page"]["count"] for r in results),
            )
        )
    return table


def run(path=None):
    sets, raw = lean.snapshot()
    sites = sets["fr"]
    x = np.stack([raw(s.domain) for s in sites])
    y = np.log([s.pv for s in sites])
    t = lean.compare(x, y)
    rows = records(sites, y, t)
    previous = load(STUDIES / "monthly-results.json")["trials"]["month"]
    for row, old in zip(rows, previous, strict=True):
        if any(row[k] != old[k] for k in ("domain", "actual", "fold", "near")) or not np.isclose(
            row["baseline"], old["estimate"], rtol=1e-10
        ):
            raise ValueError("Original split, labels, support or baseline changed")
    pro = np.array([s.group == "pro" for s in sites])
    subset = [s for s in sites if s.group == "pro"]
    professional = records(subset, y[pro], lean.evaluate(x[~pro], y[~pro], x[pro], SEED, 0))
    other = sets["us"]
    transfer = records(
        other,
        np.log([s.pv for s in other]),
        lean.evaluate(x, y, np.stack([raw(s.domain) for s in other]), SEED, 0),
    )

    archive = load_rows()
    replay = historical(rows, archive)
    checks = dict(
        lean=report(rows, True),
        lean_all=report(rows),
        lean_pro=report(professional),
        lean_transfer=report(transfer),
        lean_oct=replay["2026-10-verified"]["all"],
    )
    panels = paired(rows)
    curve = learning_curve(sites, x, y, t)
    write_json(
        RESULTS,
        dict(
            checks=checks,
            history=replay,
            curve=curve,
            panels=panels,
            depth=depth(sites, x, y, t),
            trials=dict(month=rows, professional=professional, transfer=transfer),
        ),
    )
    write_json(
        PUBLIC / "lean-summary.json",
        dict(**checks, paired=panels["both"], sizes=summarize_curve(curve)),
    )
    if path:
        export(path, rows, archive)
    for name, r in checks.items():
        print(name, r["count"], r["target"], r["current"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path)
    with threadpool_limits(limits=1):
        run(parser.parse_args().csv)
