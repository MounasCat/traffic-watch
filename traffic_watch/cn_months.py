"""Reconcile public calendar-month counters, then hold out entire sites or later months."""

import argparse
import calendar
import csv
import hashlib
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

import numpy as np

from .disclosures import MANIFEST, validate
from .io import write_json
from .reach import score
from .signal_sources import PUBLIC, STUDIES, load
from .sitemap_month import fit, fit_structure, forecast, training, without_alternates
from .sparse_month import estimate

TZ = ZoneInfo("Asia/Shanghai")
INPUT = STUDIES / "cn-months.json"
OUTPUT = PUBLIC / "cn-months.json"


def period(month):
    start = datetime.strptime(month + "-01", "%Y-%m-%d").replace(tzinfo=TZ)
    count = calendar.monthrange(start.year, start.month)[1]
    if start.strftime("%Y-%m") != month or month > "2026-11":
        raise ValueError("Expected a completed calendar month in this snapshot")
    return start, count


def reported_days(month, stats, daily):
    """Reconcile a positive public PV total with its explicitly dated observations.

    Umami sends a date label or a midnight label in the requested time zone.
    Do not truncate arbitrary timestamps, coerce counts or fill absent dates.
    """
    _, length = period(month)
    total = stats.get("pageviews")
    if isinstance(total, dict):
        total = total.get("value")
    rows = daily.get("pageviews")
    if type(total) is not int or total <= 0 or not isinstance(rows, list):
        raise ValueError("Expected a positive counter and daily bins")
    label = re.compile(re.escape(month) + r"-([0-9]{2})(?:[ T]00:00:00(?:[.]0{1,6})?Z?)?")
    days = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("x"), str):
            raise ValueError("Missing date")
        stamp = label.fullmatch(row["x"])
        if not stamp:
            raise ValueError("Outside the requested month or unexpected time")
        day = int(stamp[1])
        value = row.get("y")
        if not 1 <= day <= length or day in days or type(value) is not int or value < 0:
            raise ValueError("Duplicate date or invalid daily value")
        days[day] = value
    if sum(days.values()) != total:
        raise ValueError("Daily sum differs from monthly PV")
    return days


def verify_raw(month, stats, daily):
    def metric(k):
        value = stats.get(k)
        return value["value"] if isinstance(value, dict) else value

    days = reported_days(month, stats, daily)
    if len(days) != period(month)[1] or min(days.values()) <= 0:
        raise ValueError("Incomplete dates or nonpositive day")
    ordered = [days[day] for day in sorted(days)]
    return dict(days=ordered, visits=metric("visits"), seconds=metric("totaltime"))


def read_aggregates(site, h, m, part, cache=None):
    """Validate the exact host, region and month before reading either response."""
    start, n = period(m)
    params = dict(
        hostname=[h],
        startAt=[str(int(start.timestamp()) * 1000)],
        endAt=[str(int((start + timedelta(days=n)).timestamp()) * 1000 - 1)],
    )
    raw = []
    for kind, route in (("stats", "stats"), ("daily", "pageviews")):
        ref = part[kind]
        u = urlsplit(ref["url"])
        if kind == "daily":
            params.update(unit=["day"], timezone=[TZ.key])
        if (
            u.scheme != "https"
            or u.netloc != urlsplit(site["share"]).netloc
            or not re.fullmatch(
                r"(?:/analytics/(?:us|eu))?/api/websites/"
                + re.escape(site["tracker"])
                + "/"
                + route,
                u.path,
            )
            or (
                "/analytics/" in urlsplit(site["share"]).path
                and not u.path.startswith(
                    urlsplit(site["share"]).path.split("/share/")[0] + "/api/"
                )
            )
            or u.fragment
            or parse_qs(u.query, keep_blank_values=True, strict_parsing=True) != params
            or not re.fullmatch(r"[0-9a-f]{64}", ref["sha256"])
        ):
            raise ValueError("Unmatched hostname, filters, tracker or date range")
        if cache:
            data = (cache / ref["sha256"]).read_bytes()
            if hashlib.sha256(data).hexdigest() != ref["sha256"]:
                raise ValueError("Changed counter response")
            raw.append(json.loads(data))
    return raw


def verify_part(site, h, m, part, cache=None):
    _, n = period(m)
    raw = read_aggregates(site, h, m, part, cache)
    if cache and any(part[k] != v for k, v in verify_raw(m, *raw).items()):
        raise ValueError("Snapshot and counter output disagree")
    days = part["days"]
    if (
        len(days) != n
        or any(type(v) is not int or v <= 0 for v in days)
        or sum(days) != part["pageviews"]
    ):
        raise ValueError("Unreconciled month")
    for k in ["visits", "seconds"]:
        if part[k] is not None and (type(part[k]) is not int or part[k] < 0):
            raise ValueError("Invalid supporting metric")


def validate_sites(data, cache=None, *, groups=("student", "blog")):
    sites = data["sites"]
    if data["timezone"] != TZ.key or len({s["tracker"] for s in sites.values()}) != len(sites):
        raise ValueError("Ambiguous tracker or timezone")
    seen = set()
    for name, s in sites.items():
        root = name.removeprefix("www.")
        if (
            root in seen
            or name not in s["source"]
            or not s["months"]
            or s["group"] not in groups
            or not re.fullmatch(
                r"https://(?:[a-z0-9.-]+|cloud\.umami\.is/analytics/(?:us|eu))/share/[a-zA-Z0-9_-]+(?:/[a-zA-Z0-9._-]+)?",
                s["share"],
            )
        ):
            raise ValueError("Invalid site or public dashboard")
        seen.add(root)
        for h, refs in s["source"].items():
            if (
                h not in (root, "www." + root)
                or refs[0]["url"] != "https://" + h + "/"
                or not re.fullmatch(r"[0-9a-f]{64}", refs[0]["sha256"])
            ):
                raise ValueError("Unexpected alias or source")
        for m, r in s["months"].items():
            if set(r["hosts"]) != set(s["source"]):
                raise ValueError("Missing or unrelated alias")
            for h, part in r["hosts"].items():
                verify_part(s, h, m, part, cache)
            if r["pageviews"] != sum(v["pageviews"] for v in r["hosts"].values()):
                raise ValueError("Unmatched site total")
    return sites


def counters(record):
    signals = visit_totals(record)
    if not signals:
        return None
    visits, seconds = signals
    return visits, np.log1p(seconds / visits)


def depth(others, signals):
    # Other domains only. Never infer duration from a target's page count.
    visits, time = signals
    x, y = np.array(others).T
    base = np.median(y)
    z = x - x.mean()
    slope = (z @ (y - y.mean())) / (z @ z + 3)
    return visits * np.exp(base), visits * np.exp(max(0, y.mean() + slope * (time - x.mean())))


def visit_totals(record):
    parts = list(record["hosts"].values())
    if any(not p["visits"] or p["seconds"] is None for p in parts):
        return None
    return sum(p["visits"] for p in parts), sum(p["seconds"] for p in parts)


def dwell_training(sites, target, month):
    # One vote per *other* site. Use only months that ended before the target month.
    peers = []
    for host, site in sites.items():
        if host.removeprefix("www.") == target.removeprefix("www."):
            continue
        samples = []
        for m, r in site["months"].items():
            if m >= month or not (signals := visit_totals(r)):
                continue
            visits, seconds = signals
            extra = r["pageviews"] - visits
            if extra > 0 and seconds > 0:
                samples.append(
                    [seconds / extra, np.log1p(seconds / visits), np.log(r["pageviews"] / visits)]
                )
        if samples:
            peers.append(np.median(samples, axis=0))
    return np.asarray(peers)


def dwell_estimate(train, visits, seconds):
    if type(visits) is not int or visits <= 0 or type(seconds) is not int or seconds < 0:
        raise ValueError("访问次数须为正整数，累计秒数须为非负整数")
    if len(train) < 5:
        raise ValueError("需要至少五个其他网站的历史统计")
    dwell = float(np.median(train[:, 0]))
    return dict(estimate=round(visits + seconds / dwell), dwell=dwell, peers=len(train))


def dwell_cases(sites):
    rows = []
    for h, s in sites.items():
        for m, r in sorted(s["months"].items()):
            signals = visit_totals(r)
            if not signals:
                continue
            train = dwell_training(sites, h, m)
            if len(train) < 5:
                continue
            visits, seconds = signals
            baseline = depth(train[:, 1:], (visits, np.log1p(seconds / visits)))[1]
            prediction = dwell_estimate(train, visits, seconds)
            row = case(h, m, r["pageviews"], (baseline, prediction["estimate"]), s["share"])
            rows.append(
                dict(
                    **row,
                    visits=visits,
                    seconds=seconds,
                    dwell=prediction["dwell"],
                    peers=prediction["peers"],
                )
            )
    return rows


def structure_cases(sites, ranked, reference, *, legacy=False):
    pool = training(sites, ranked, structured=True)
    if legacy:
        # Also restore the old held-out residuals used to construct the interval.
        pool = {h: (without_alternates(d), pv) for h, (d, pv) in pool.items()}
    rows = []
    for old in reference:
        h = old["host"]
        row = dict(old, baseline=old["estimate"], support="tier" if h in ranked else "missing")
        if h in pool:
            target = pool[h][0]
            train = [v for k, v in pool.items() if h != k]
            point = fit_structure(train, target)
            sizes = [d["pages"] for d, _ in train]
            ok = min(sizes) <= target["pages"] <= max(sizes)
            row.update(
                estimate=round(point),
                support="structure" if ok else "outside",
                **{k: target[k] for k in ("content", "directories", "links")},
            )
            if "topics" in target:
                row.update(
                    topics=target["topics"],
                    parents=target["parents"],
                    unadjusted=round(fit_structure(train, without_alternates(target))),
                )
            if ok:
                trial = forecast(pool, h, target)
                if trial["estimate"] != row["estimate"]:
                    raise ValueError("Inconsistent production forecast")
                row.update(low=trial["low"], high=trial["high"])
        rows.append(row)
    return rows


def earlier_cases(sites, keys, trials):
    """Reuse November leave-site-out estimates verbatim, without refitting on earlier PV."""
    matched = {r["host"]: r for r in trials}
    missing = [r["actual"] for r in trials if r["support"] != "tier"]
    fallback = np.exp(np.median(np.log(missing)))
    rows = []
    seen = set()
    for h, m in keys:
        if (h, m) in seen or m not in ("2026-04", "2026-05", "2026-06"):
            raise ValueError("Unexpected supplementary sample")
        seen.add((h, m))
        s = sites[h]
        pv = s["months"][m]["pageviews"]
        if h in matched:
            row = matched[h]
            rows.append(dict(row, month=m, actual=pv))
        else:
            # No November label and no usable map. Preserve this failure in the denominator.
            if "map" in s or "2026-11" in s["months"]:
                raise ValueError("Unmatched supplementary site")
            rows.append(dict(**case(h, m, pv, (fallback, fallback), s["share"]), support="missing"))
    return rows


def target_metrics(rows, field="estimate"):
    factors = [max(r[field] / r["actual"], r["actual"] / r[field]) for r in rows]
    return dict(hits=sum(v < 1.8 for v in factors), worst=round(max(factors), 4))


def summary(rows):
    result = dict(count=len(rows), sites=len({r["host"] for r in rows}))
    for method in ("baseline", "estimate"):
        result[method] = score(np.abs(np.log([r[method] / r["actual"] for r in rows])))
    result["target"] = {k: target_metrics(rows, k) for k in ("baseline", "estimate")}
    return result


def case(host, m, pv, pair, url):
    return dict(
        host=host, month=m, actual=pv, baseline=round(pair[0]), estimate=round(pair[1]), url=url
    )


def previous_case(host, site, month):
    """Replay the existing weekday rule without any observations from the target month."""
    start, n = period(month)
    before = (start - timedelta(days=1)).strftime("%Y-%m")
    last = site["months"].get(before)
    if not last:
        return None
    history = np.sum([p["days"] for p in last["hosts"].values()], axis=0)
    weeks = history[-28:].reshape(4, 7)
    smooth = np.average(weeks, weights=[1, 1, 2, 4], axis=0)
    pair = (last["pageviews"], np.resize(smooth, n).sum())
    return case(host, month, site["months"][month]["pageviews"], pair, site["share"])


def evaluate(sites, sparse):
    assisted = []
    previous = []
    cold = []
    blind = []
    available = {
        name: s["months"]["2026-11"]["pageviews"]
        for name, s in sites.items()
        if "2026-11" in s["months"]
    }
    ranked = {
        name for name in available if name in sparse["hosts"] and len(sites[name]["source"]) == 1
    }
    pool = training(sites, ranked)
    retrospective = []
    supported = []
    for h, s in sites.items():
        for m, r in sorted(s["months"].items()):
            pv = r["pageviews"]
            if trial := previous_case(h, s, m):
                previous.append(trial)
            if m != "2026-11":
                continue
            tier = sparse["hosts"].get(h)
            if tier and len(s["source"]) == 1:
                cold.append(case(h, m, pv, estimate(sparse["peers"], tier), s["share"]))
            # Score even those sites that would receive no estimate in the UI.
            other_pv = [v for name, v in available.items() if name != h]
            missing = [v for name, v in available.items() if name != h and name not in ranked]
            base = np.exp(np.median(np.log(other_pv)))
            pred = (
                estimate(sparse["peers"], tier)[1]
                if h in ranked
                else np.exp(np.median(np.log(missing)))
            )
            blind.append(case(h, m, pv, (base, pred), s["share"]))
            # December sitemaps are after the fact. Keep separate from all aligned signals.
            entries = [v for other, v in pool.items() if h != other]
            revision = fit(entries, pool[h][0]) if h in pool else pred
            observation = case(h, m, pv, (pred, revision), s["share"])
            if h in pool:
                observation.update(pages=pool[h][0], map=s["map"]["documents"][0]["url"])
                sizes = [count for count, _ in entries]
                if min(sizes) <= pool[h][0] <= max(sizes):
                    forecasted = forecast(pool, h, pool[h][0])
                    if forecasted["estimate"] != observation["estimate"]:
                        raise ValueError("Sitemap and historical model differ")
                    supported.append(
                        dict(**observation, low=forecasted["low"], high=forecasted["high"])
                    )
            retrospective.append(observation)
            signals = counters(r)
            if not signals:
                continue
            train = []
            for other, site in sites.items():
                if other == h or m not in site["months"]:
                    continue
                entry = site["months"][m]
                metrics = counters(entry)
                if metrics:
                    train.append((metrics[1], np.log(entry["pageviews"] / metrics[0])))
            if len(train) >= 5:
                assisted.append(case(h, m, pv, depth(train, signals), s["share"]))
    structured = structure_cases(sites, ranked, retrospective)
    legacy = structure_cases(sites, ranked, retrospective, legacy=True)
    return dict(
        legacyStructure=legacy,
        legacyEligible=[r for r in legacy if r["support"] == "structure"],
        structure=structured,
        eligible=[r for r in structured if r["support"] == "structure"],
        dwell=dwell_cases(sites),
        cold=cold,
        blind=blind,
        assisted=assisted,
        previous=previous,
        sitemap=retrospective,
        supported=supported,
    )


def commercial(rows):
    # Respect the filing date, not just the month at the head of the table.
    points = [r for r in rows if r.get("monthlyPv") and r["host"] == "m18.com"]

    def latest(rs):
        return max(rs, key=lambda entry: entry["month"])["monthlyPv"]

    cases = []
    for now in sorted(points, key=lambda r: r["month"]):
        m = now["month"]
        known = [
            r for r in points if date.fromisoformat(r["filingDate"]) < date.fromisoformat(m + "-01")
        ]
        same = [r for r in known if r["month"][5:] == m[5:]]
        if not same:
            continue
        cases.append(
            case(now["host"], m, now["monthlyPv"], (latest(same), latest(known)), now["url"])
        )
    return cases


def run(args):
    dataset = load(INPUT)
    sites = validate_sites(dataset, args.cache)
    disclosures = load(MANIFEST)
    validate(disclosures)
    sparse = load(PUBLIC / "sparse-month.json")
    cases = evaluate(sites, sparse)
    cases["earlier"] = earlier_cases(sites, dataset["supplement"]["keys"], cases["structure"])
    cases["legacyEarlier"] = earlier_cases(
        sites, dataset["supplement"]["keys"], cases["legacyStructure"]
    )
    cases["commercial"] = commercial(disclosures)
    checks = {k: summary(v) for k, v in cases.items() if v}
    print(checks)
    compact = []
    for h, s in sites.items():
        for m, r in sorted(s["months"].items()):
            group = (
                "高校学生社区独立站"
                if s["group"] == "student"
                else "备案个人站"
                if s["filing"]
                else "中文个人站（境内归属未核实）"
            )
            amounts = " + ".join(f"{name} {v['pageviews']:,}" for name, v in r["hosts"].items())
            compact.append(
                dict(
                    host=h,
                    name=s["title"],
                    metric="月度 PV",
                    scope=group,
                    period=m,
                    value=format(r["pageviews"], ","),
                    url=s["share"],
                    kind="Umami 公开统计",
                    quote=f"{amounts}。北京时间逐日合计与完整自然月统计一致。",
                    hosts=list(s["source"]),
                    monthlyPv=r["pageviews"],
                )
            )
    write_json(OUTPUT, dict(rows=compact, checks=checks, cases=cases))
    pool = training(sites, sparse["hosts"], structured=True)
    examples = {}
    for h, entry in dataset.get("examples", {}).items():
        if h in sites or not entry["documents"][0]["url"].startswith(f"https://{h}/"):
            raise ValueError("Invalid example host")
        examples[h] = dict(
            **forecast(pool, h, entry),
            url=entry["documents"][0]["url"],
            **{k: entry[k] for k in ("content", "directories", "links")},
        )
    write_json(PUBLIC / "sitemap-examples.json", examples)
    if args.csv:
        with args.csv.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    "网站",
                    "范围",
                    "自然月",
                    "公开PV",
                    "估算条件",
                    "基准PV",
                    "估算PV",
                    "基准误差倍数",
                    "估算误差倍数",
                    "来源",
                    "站点地图网址数",
                    "站点地图",
                    "误差严格小于1.8倍",
                    "适用性",
                    "内容页",
                    "内容目录",
                    "首页内链",
                    "访问次数",
                    "访问总时长（秒）",
                    "校准秒数",
                    "合并互认译文后内容页",
                    "合并互认译文后目录",
                    "合并前结构估算PV",
                ]
            )
            labels = {
                "legacyEarlier": "旧版纯网址 · 11 月留站估计回看 4 至 6 月 · 全部",
                "legacyStructure": "旧版纯网址 · 12 月首页及地图回看 11 月 · 全部",
                "legacyEligible": "旧版纯网址 · 首页及地图 · 仅规模范围内",
                "earlier": "纯网址 · 11 月留站估计回看 4 至 6 月 · 全部",
                "structure": "纯网址 · 12 月首页及地图回看 11 月 · 全部",
                "eligible": "纯网址 · 首页及地图 · 仅规模范围内",
                "dwell": "额外使用当月访问次数与时长 · 仅以其他网站更早月份校准",
                "supported": "纯网址 · 12 月站点地图回看 11 月 · 规模在范围内",
                "sitemap": "纯网址 · 12 月站点地图回看 11 月",
                "cold": "纯网址 · 地区档位",
                "blind": "纯网址 · 含无排名时的其他站中位数对照",
                "assisted": "已知访问次数和时长 · 整站留出",
                "previous": "仅用上月逐日 PV",
                "commercial": "仅用此前已披露的月 PV",
            }
            for row in compact + [r for r in disclosures if "monthlyPv" in r]:
                key = row["host"], row["period"]
                actual = row["monthlyPv"]
                matches = [
                    (labels[k], r)
                    for k, v in cases.items()
                    for r in v
                    if (r["host"], r["month"]) == key
                ]
                for label, r in matches or [("只作披露", {})]:
                    estimates = [r.get(c, "") for c in ("baseline", "estimate")]
                    errors = [round(max(v / actual, actual / v), 4) if v else "" for v in estimates]
                    writer.writerow(
                        [
                            key[0],
                            row["scope"],
                            key[1],
                            row["value"] if key[0] == "sogua.com" else actual,
                            label,
                            *estimates,
                            *errors,
                            row["url"],
                            r.get("pages", ""),
                            r.get("map", ""),
                            (
                                "是"
                                if max(r["estimate"] / actual, actual / r["estimate"]) < 1.8
                                else "否"
                            )
                            if r
                            else "",
                            {
                                "missing": "无地图，仅压力测试",
                                "outside": "规模越界，仅压力测试",
                                "tier": "仅档位参考",
                                "structure": "可试算",
                            }.get(r.get("support"), ""),
                            *[
                                r.get(k, "")
                                for k in [
                                    "content",
                                    "directories",
                                    "links",
                                    "visits",
                                    "seconds",
                                    "dwell",
                                    "topics",
                                    "parents",
                                    "unadjusted",
                                ]
                            ],
                        ]
                    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--csv", type=Path)
    run(parser.parse_args())
