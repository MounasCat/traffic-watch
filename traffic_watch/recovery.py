"""Evaluate naturally missing CrUX signals and check frozen portal forecasts."""

import hashlib

import numpy as np
from scipy.spatial.distance import cdist
from sklearn.model_selection import KFold
from threadpoolctl import threadpool_limits

from .adaptive import stack
from .cn_common import root
from .cn_reports import government
from .cn_sectors import validate
from .cn_transfer import regional_uncertainty
from .domestic import host, tier
from .io import write_json
from .pv_ensemble import paired_interval
from .reach import SEED, linear, regression, score
from .reach_sources import INDEX
from .sector_study import independent
from .signal_sources import PUBLIC, ROOT, STUDIES, load

FROZEN = "336a72bf21236fc4a932b202dad6af717939cac235d8901d9edbce5a878deb51"
EXPERTS = ["rank", "links", "history", "neighbors"]


def inputs(row):
    # Only the presence flag may see November. Counts, tier and heat stay hidden.
    rank, harmonic, pr, hosts = row[:4]
    prior = row[4:9]
    hits = [i for i, w in enumerate(prior) if w]
    return [
        np.log(rank or 2_000_000),
        np.log(harmonic),
        np.log(pr),
        np.log(hosts),
        np.log1p(sum(prior) / 5),
        len(hits),
        hits[-1] + 1 if hits else 0,
        np.log1p(prior[hits[-1]]) if hits else 0,
        int(bool(row[9])),
    ]


def state(row):
    if row[9]:
        return "current"
    return "gap" if any(row[4:9]) else "absent"


def predict(x, y, query):
    center, scale = x.mean(axis=0), np.maximum(x.std(axis=0), 0.25)
    z, q = (x - center) / scale, (query - center) / scale
    estimates = [linear(q[:, :n], regression(z[:, :n], y)) for n in (1, 4, 9)]
    ids = cdist(q, z).argsort(axis=1, kind="stable")[:, :12]
    return np.column_stack([*estimates, np.median(y[ids], axis=1)])


def fit_weights(x, y):
    oof = np.empty((len(y), len(EXPERTS)))
    for tr, te in KFold(4, shuffle=True, random_state=SEED).split(x):
        oof[te] = predict(x[tr], y[tr], x[te])
    return stack(oof, y)


def statistics(rows):
    actual = np.log([r["pv"] for r in rows])
    errors = {
        key: abs(actual - np.log([r["methods"][key] for r in rows])) for key in rows[0]["methods"]
    }
    stats = dict(count=len(rows), metrics={key: score(e) for key, e in errors.items()})
    if "stack" in errors:
        stats["ratioCI"] = paired_interval(errors["rank"], errors["stack"])
    if "robust" in errors:
        paired = regional_uncertainty([dict(r, **r["methods"]) for r in rows], ["rank", "robust"])
        stats["ratioCI"] = paired["ratioCI"]["robust"]
        stats["regions"] = paired["regions"]
    return stats


def evaluate(records, index):
    names = sorted(records)
    if len({h.split(".")[-2] + "." + h.split(".")[-1] for h in names}) != len(names):
        raise ValueError("Shared parent domain")
    x = np.array([inputs(index[h]) for h in names])
    y = np.log([records[h][0] for h in names])
    rows, weights = [], []
    for fold, (tr, te) in enumerate(KFold(5, shuffle=True, random_state=SEED).split(x)):
        w = fit_weights(x[tr], y[tr])
        weights.append(w.round(8).tolist())
        pred = predict(x[tr], y[tr], x[te])
        # Transfer control: discard absent sites from training, never from scoring.
        full = tr[x[tr, -1] == 1]
        control = predict(x[full], y[full], x[te])[:, 2]
        values = np.exp(np.column_stack([pred, pred @ w, control]))
        for i, v in zip(te, values, strict=True):
            h = names[i]
            rows.append(
                dict(
                    domain=h,
                    fold=fold,
                    state=state(index[h]),
                    pv=records[h][0],
                    url=records[h][1],
                    methods=dict(
                        zip([*EXPERTS, "stack", "completeOnly"], v.round(6).tolist(), strict=True)
                    ),
                )
            )
    return dict(
        rows=rows,
        weights=weights,
        summary={
            group: statistics([r for r in rows if r["state"] == group])
            for group in ("absent", "gap", "current")
        },
    )


def samples(index):
    publishers = {}
    for r in independent(load(STUDIES / "sectors.json")["fr"]["rows"]):
        if len(r["domains"]) != 1 or r["domains"][0] not in index:
            continue
        h = r["domains"][0]
        if h in publishers:
            raise ValueError("Repeated domain")
        publishers[h] = (r["pv"], "https://www.acpm.fr" + r["path"])
    us = load(PUBLIC / "pv-cohort.json")
    if (us["start"], us["end"]) != ("2026-11-11", "2026-12-10"):
        raise ValueError("Unexpected DAP window")
    fed = {h: (r[4], "https://analytics.usa.gov/") for h, r in us["rows"].items() if h in index}
    return {"fr": publishers, "us": fed}


def domestic():
    # Join the same province-held-out predictions, never a 2026 rank to a 2025 PV.
    signals = load(ROOT / "data/china/signals.json")
    if [date[:7] for date, _ in signals["months"]] != [f"2025-{m:02}" for m in range(1, 13)]:
        raise ValueError("Wrong year")
    old = {r["host"]: r for r in load(STUDIES / "domestic-holdouts.json") if r.get("supported")}
    rows = []
    for r in load(STUDIES / "precision-results.json")["cn"]["rows"]:
        h = r["series_id"]
        b = old[h]
        if (b["pv"], b["site"], b["estimate"]) != (r["pv"], r["site"], r["base"]):
            raise ValueError("Unmatched holdout")
        if any(signals["ranks"].get(root(r), [[], []])[1]):
            continue
        rows.append(
            dict(
                domain=h,
                pv=r["pv"],
                site=r["site"],
                methods=dict(rank=b["rankOnly"], links=b["estimate"], robust=r["robust"]),
            )
        )
    return dict(rows=rows, summary=statistics(rows))


def check_reports(official):
    path = PUBLIC / "portal-extension.json"
    if hashlib.sha256(path.read_bytes()).hexdigest() != FROZEN:
        raise ValueError("Changed forecast snapshot")
    forecasts = load(path)["forecasts"]
    directory = load(STUDIES / "precision-inputs.json")["directory"]["portals"]
    archive = load(ROOT / "data/china/reports.json") + load(PUBLIC / "cn-supplement.json")
    validate(archive + official)
    seen = {host(r) for r in archive}
    checks = []
    for r in official:
        h = host(r)
        f = forecasts[h]
        if (
            r["year"] != 2025
            or f["year"] != 2025
            or h in seen
            or not government(r["url"])
            or r["kind"] != "portal"
            or tier(r) != f["group"]
            or r["site"][:6] != directory[h].ljust(6, "0")
            or len(r["sha256"]) != 64
            or not 0 < r["uv"] <= r["pv"]
        ):
            raise ValueError("Report does not match prediction")
        seen.add(h)
        checks.append(
            dict(
                domain=h,
                pv=r["pv"],
                url=r["url"],
                name=r["name"],
                lower=f["lower"],
                upper=f["upper"],
                group=f["group"],
                methods={"frozen": f["estimate"]},
            )
        )
    return dict(
        rows=checks,
        summary=dict(
            **statistics(checks), covered=sum(r["lower"] <= r["pv"] <= r["upper"] for r in checks)
        ),
        digest=FROZEN,
    )


def build():
    index = load(INDEX)["rows"]
    with threadpool_limits(limits=1):
        report = {key: evaluate(records, index) for key, records in samples(index).items()}
    report["cn"] = domestic()
    report["audit"] = check_reports(load(PUBLIC / "cn-verification.json"))
    return report


if __name__ == "__main__":
    output = build()
    write_json(STUDIES / "recovery.json", output)
    summary = {k: v["summary"] for k, v in output.items()}
    summary["audit"]["rows"] = [
        dict(
            host=r["domain"],
            estimate=r["methods"]["frozen"],
            **{k: r[k] for k in ("lower", "upper", "url", "pv", "name")},
        )
        for r in output["audit"]["rows"]
    ]
    write_json(PUBLIC / "recovery.json", summary)
