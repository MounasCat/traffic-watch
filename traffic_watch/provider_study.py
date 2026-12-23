"""Offline audit only. No calls to traffic vendors and no changes to production predictions."""

import argparse
import csv
import math
import random
import re
from hashlib import sha256
from pathlib import Path
from statistics import median
from zipfile import ZipFile

import numpy as np
from lxml import etree
from threadpoolctl import threadpool_limits

from .io import staged_file
from .monthly import compare, features
from .reach import SEED, cohorts
from .regional_sources import INDEX, REGIONAL
from .sector_study import independent
from .signal_sources import PUBLIC, STUDIES, load

DATA = STUDIES / "provider-study.json"
PAPER = "https://doi.org/10.1371/journal.pone.0268212.s001"
PAPER_SHA = "f2fd5d22263f9db82c1cde258424d3c793ed876427bff94ec7b2d20c15aa594e"
URLS = {
    "Semrush": "https://www.semrush.com/website/{}/overview/",
    "Similarweb": "https://www.similarweb.com/website/{}/",
}


def paper_rows(path):
    """Reproduce the extract from Jansen, Jung & Salminen (2022), S1, tables 1–3."""
    if sha256(path.read_bytes()).hexdigest() != PAPER_SHA:
        raise ValueError("Unexpected PLOS supplement")
    with ZipFile(path) as z:
        xml = etree.fromstring(
            z.read("word/document.xml"), etree.XMLParser(no_network=True, resolve_entities=False)
        )
    tables = []
    for table in xml.findall(".//{*}tbl"):
        rows = [
            ["".join(c.itertext()).strip() for c in r.findall("{*}tc")]
            for r in table.findall("{*}tr")
        ]
        if [row[0] for row in rows[1:]] != [str(i) for i in range(1, 87)]:
            raise ValueError("Unmatched study IDs")
        tables.append(rows)
    meta, ga, sw = tables
    if ga[0][1] != "Average Monthly Visits" or ga[0] != sw[0] or meta[0][2] != "Country":
        raise ValueError("Unexpected study columns")
    return [
        dict(id=i, country=meta[i][2], actual=float(ga[i][1]), estimated=float(sw[i][1]))
        for i in range(1, 87)
    ]


def metrics(actual, estimates):
    y, p = np.asarray(actual, dtype=float), np.asarray(estimates, dtype=float)
    if (
        y.ndim != 1
        or not len(y)
        or y.shape != p.shape
        or not np.all(np.isfinite([y, p]))
        or min(y.min(), p.min()) <= 0
    ):
        raise ValueError("Expected matching positive, finite measurements")
    errors = np.maximum(y / p, p / y)
    q = np.exp(np.quantile(np.log(errors), [0.5, 0.9, 1])).round(4)
    return dict(
        n=len(y),
        hits=int((errors < 1.8).sum()),
        median=float(q[0]),
        p90=float(q[1]),
        worst=float(q[2]),
    )


def correction(pairs):
    # Estimate the typical multiplicative bias on reference sites only.
    return math.exp(median(math.log(y / p) for y, p in pairs))


def paper_audit(rows):
    if [r["id"] for r in rows] != list(range(1, 87)):
        raise ValueError("Invalid paper IDs")

    def adjust(key, target):
        return target["estimated"] * correction(
            (a["actual"], a["estimated"]) for a in rows if a[key] != target[key]
        )

    return [
        {**r, "other_sites": adjust("id", r), "other_countries": adjust("country", r)} for r in rows
    ]


def groups(domains):
    # The first three domains were exploratory. Freeze the two sets separately.
    pilot = domains[:3] + domains[9::14]
    validation = random.Random(42).sample([h for h in domains if h not in pilot], 15)
    return {"pilot": pilot, "validation": validation}


def unpack(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?[KMB]?", value
    ):
        raise ValueError("Expected displayed visits, not missing or censored values")
    n = float(value.rstrip("KMB").replace(",", "")) * {"K": 1e3, "M": 1e6, "B": 1e9}.get(
        value[-1], 1
    )
    if not math.isfinite(n) or n <= 0:
        raise ValueError("Invalid visits")
    return n


def implied(record):
    if record["status"] != "ok":
        if (
            record["status"] not in ("404", "redirect", "limit")
            or {"visits", "pages"} & record.keys()
        ):
            raise ValueError("Invalid missing result")
        return None
    d = float(record["pages"])
    if not math.isfinite(d) or d < 1:
        raise ValueError("Invalid pages per visit")
    return unpack(record["visits"]) * d


def join(data):
    if data["month"] != "2026-11" or data["paperURL"] != PAPER or data["paperSHA"] != PAPER_SHA:
        raise ValueError("Incompatible sources")
    fr = {r["domain"]: r for r in load(STUDIES / "monthly-results.json")["trials"]["month"]}
    cn = {r["host"]: r for r in load(PUBLIC / "cn-months.json")["cases"]["structure"]}
    expected = {**groups(list(fr)), "examples": ["lemonde.fr", "actu.fr"], "chinese": list(cn)}
    if set(data["reports"]) != set(expected):
        raise ValueError("Unmatched cohorts")
    result = []
    for group, hosts in expected.items():
        reports = data["reports"][group]
        if [r["host"] for r in reports] != hosts:
            raise ValueError("Wrong domain or sample order")
        provider = "Semrush" if group in {"pilot", "validation"} else "Similarweb"
        for r in reports:
            host = r["host"]
            if r["url"] != URLS[provider].format(host) or not re.fullmatch(
                "[0-9a-f]{64}", r["sha256"]
            ):
                raise ValueError("Invalid evidence")
            label = (cn if group == "chinese" else fr)[host]
            supported = label.get("support", "structure") == "structure"
            result.append(
                dict(
                    **r,
                    provider=provider,
                    group=group,
                    actual=label["actual"],
                    reference=label.get("source") or label.get("url"),
                    project=label["estimate"] if supported else None,
                    estimated=implied(r),
                )
            )
    return result


def panels(rows):
    # None means no comparable measurement. Never replace it by zero or a reference median.
    multiplier = correction(
        (r["actual"], r["estimated"])
        for r in rows
        if r["group"] == "pilot" and r["estimated"] is not None
    )
    adjusted = []
    for r in rows:
        p, q = r["estimated"], r["project"]
        combined = math.sqrt(p * q) if p and q else None
        test = r["group"] == "validation"
        adjusted.append(dict(**r, blend=combined, corrected=p * multiplier if test and p else None))
    return adjusted, multiplier


def summary(rows, keys):
    return {key: metrics([r["actual"] for r in rows], [r[key] for r in rows]) for key in keys}


def compare_depth(seed=SEED):
    # Same domains, same public covariates and outer folds for both factors.
    index = load(INDEX)["rows"]
    regions = load(REGIONAL)["rows"]
    sites = cohorts(index)["fr"]
    ledger = independent(load(STUDIES / "sectors.json")["fr"]["rows"])
    n = {r["domains"][0]: r["visits"] for r in ledger if len(r["domains"]) == 1}
    x = np.stack([features(index[s.domain], regions.get(s.domain, [0] * 12)) for s in sites])
    y = np.array([s.pv for s in sites])
    v = np.array([n[s.domain] for s in sites])
    direct, visits, depth = [compare(x, np.log(t), seed) for t in (y, v, y / v)]
    if seed == SEED:
        old = load(STUDIES / "monthly-results.json")["trials"]["month"]
        for s, p, r in zip(sites, direct, old, strict=True):
            if (s.domain, s.pv, p[4]) != (r["domain"], r["actual"], r["fold"]) or not math.isclose(
                math.exp(p[0]), r["estimate"], rel_tol=1e-9
            ):
                raise ValueError("Different reference prediction or fold")
    pv = np.exp(direct[:, 0])
    visit = np.exp(visits[:, 0])
    pages = np.maximum(1, np.exp(depth[:, 0]))
    return dict(
        direct=metrics(y, pv),
        split=metrics(y, visit * pages),
        blend=metrics(y, np.sqrt(pv * visit * pages)),
        visits=metrics(v, visit),
        depth=metrics(y / v, pages),
        observed_visits=metrics(y, v * pages),
    )


def export(path, rows, paper):
    columns = [
        "数据组",
        "网站或论文编号",
        "期间",
        "指标",
        "产品",
        "状态",
        "公开访问估值",
        "每次访问页数",
        "参照值",
        "产品估计或推算值",
        "项目留出估计",
        "几何平均",
        "校准后",
        "产品误差倍数",
        "项目误差倍数",
        "融合误差倍数",
        "校准后误差倍数",
        "产品来源",
        "参照来源",
        "响应 SHA256",
    ]
    names = {
        "pilot": "探索组",
        "validation": "复核组",
        "examples": "法国个案",
        "chinese": "中文网站",
    }
    status = {
        "ok": "有数据",
        "limit": "查询限额",
        "redirect": "跳转，未合并",
        "404": "未找到公开报告",
    }

    def numbers(y, *values):
        return [round(v, 4) if v else "" for v in values] + [
            round(max(v / y, y / v), 4) if v else "" for v in values
        ]

    with staged_file(path) as tmp, tmp.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        for r in rows:
            y = r["actual"]
            writer.writerow(
                [
                    names[r["group"]],
                    r["host"],
                    "2026-11",
                    "月 PV",
                    r["provider"],
                    status[r["status"]],
                    r.get("visits", ""),
                    r.get("pages", ""),
                    y,
                    *numbers(y, r["estimated"], r["project"], r["blend"], r["corrected"]),
                    r["url"],
                    r["reference"],
                    r["sha256"],
                ]
            )
        for r in paper:
            y = r["actual"]
            writer.writerow(
                [
                    "PLOS ONE",
                    r["id"],
                    "2019-09 至 2020-08",
                    "月均访问次数",
                    "Similarweb",
                    "有数据",
                    r["estimated"],
                    "",
                    y,
                    *numbers(y, r["estimated"], None, None, r["other_sites"]),
                    PAPER,
                    PAPER,
                    PAPER_SHA,
                ]
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paper", type=Path, help="Optional original PLOS supplement DOCX")
    parser.add_argument("--csv", type=Path)
    parser.add_argument(
        "--split", action="store_true", help="Replay five partitions of the URL-only experiment"
    )
    args = parser.parse_args()
    data = load(DATA)
    if args.paper and data["paper"] != paper_rows(args.paper):
        raise ValueError("PLOS extract mismatch")
    paper = paper_audit(data["paper"])
    print("Visits", summary(paper, ["estimated", "other_sites", "other_countries"]))
    rows, multiplier = panels(join(data))
    print("Pilot multiplier", multiplier)
    for key in ("pilot", "validation", "both"):
        subset = [
            r for r in rows if r["provider"] == "Semrush" and (r["group"] == key or key == "both")
        ]
        available = [r for r in subset if r["estimated"]]
        methods = ["estimated", "project", "blend"] + (["corrected"] if key == "validation" else [])
        print(key, len(available), "/", len(subset), summary(available, methods))
        outside = sum(
            min(r["estimated"], r["project"]) >= r["actual"] * 1.8
            or max(r["estimated"], r["project"]) * 1.8 <= r["actual"]
            for r in available
        )
        print("Outside target for both estimates in the same direction", outside)
        print(
            "With fallback",
            metrics([r["actual"] for r in subset], [r["blend"] or r["project"] for r in subset]),
        )
    if args.csv:
        export(args.csv, rows, paper)
    if args.split:
        with threadpool_limits(limits=1):
            for seed in [SEED, 7, 17, 2024, 2026]:
                print(seed, compare_depth(seed))


if __name__ == "__main__":
    main()
