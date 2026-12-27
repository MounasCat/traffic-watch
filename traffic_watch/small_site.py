"""Self-contained URL signals for monthly PV.

Given a public homepage, the site's optional sitemap counts and an as-of date,
this module issues no requests. Neither a target counter nor a tracker ID is
used. Map keys follow traffic_watch.sitemap_month.read_maps().
"""

import re
from dataclasses import dataclass
from datetime import date
from math import ceil, exp, log, sqrt
from statistics import median
from urllib.parse import urljoin, urlsplit

import numpy as np
from lxml import html

from .sitemap_month import home_links, structure, without_alternates

MONTH = "2026-11"
AS_OF = date(2026, 11, 30)

# YYYY-MM-DD, YYYY/MM/DD, YYYY.MM.DD and Chinese date labels.
_DAY = re.compile(r"(?<!\d)(20\d{2})\s*(?:[-./]|年)\s*(\d{1,2})\s*(?:[-./]|月)\s*(\d{1,2})(?!\d)")
_ARCHIVE = re.compile(r"/(?:archives?|timeline)(?:[./]|$)", re.IGNORECASE)


def publication_dates(tree, as_of: date) -> set[date]:
    """Extract distinct calendar dates under the fixed retrospective cutoff."""
    # Script, style and embedded JSON often contain build dates. Keep only
    # visible labels plus <time datetime>, which may use relative display text.
    text = tree.xpath(
        "//body//text()[not(ancestor::script or ancestor::style or ancestor::svg "
        "or ancestor::noscript or ancestor::template)]"
        " | //time[not(ancestor::template or ancestor::noscript)]/@datetime"
    )
    observed = set()
    for y, m, d in _DAY.findall(" ".join(t.strip() for t in text if t.strip())):
        try:
            day = date(int(y), int(m), int(d))
        except ValueError:
            continue
        if day <= as_of:
            observed.add(day)
    return observed


def home_signals(raw: bytes, host: str, as_of: date = AS_OF) -> dict:
    """Return only aggregate metadata. Script text and future dates are ignored."""
    base = home_links(raw, host)
    tree = html.document_fromstring(raw, parser=html.HTMLParser(encoding="utf-8", no_network=True))
    observed = publication_dates(tree, as_of)

    external = set()
    archive = False
    for link in tree.xpath("//a/@href"):
        try:
            target = urlsplit(urljoin("https://" + host + "/", link.strip()))
        except ValueError:
            continue
        name = target.hostname
        if target.scheme not in ("https", "http") or not name or target.username is not None:
            continue
        if name == host:
            archive |= bool(_ARCHIVE.match(target.path))
        else:
            external.add(name.removeprefix("www."))
    return dict(
        **base,
        datedDays=len(observed),
        daysSince=(as_of - max(observed)).days if observed else None,
        archive=archive,
        external=len(external),
    )


def design(home: dict, sitemap: dict | None = None) -> tuple[bool, list[float | None]]:
    """Separate homepages with a time-ordered feed from relatively undated pages."""
    landing = home["datedDays"] < 2 and not home["archive"]
    if sitemap is None:
        size = depth = None
    else:
        content, directories, _ = structure(sitemap)
        size = np.log1p(content)
        depth = np.log1p(directories)
        if "topics" in sitemap:
            # Same treatment of reciprocal translations during training and serving.
            size = (size + np.log1p(sitemap["topics"])) / 2
            depth = (depth + np.log1p(sitemap["parents"])) / 2
    age = home["daysSince"]
    days = min(365, age) if age is not None else 365
    return landing, [
        size,
        depth,
        np.log1p(home["links"]),
        np.log1p(home["external"]),
        np.log1p(days / 30),
    ]


def validate_home(home: dict, digest: str, sitemap: dict | None = None) -> None:
    """Reject mixed homepage versions, missing observations and extra target fields."""
    age = home.get("daysSince")
    if (
        set(home) != {"links", "homeSha256", "datedDays", "daysSince", "archive", "external"}
        or home["homeSha256"] != digest
        or not re.fullmatch(r"[a-f0-9]{64}", digest)
        or type(home["archive"]) is not bool
        or any(type(home[k]) is not int or home[k] < 0 for k in ("datedDays", "links", "external"))
        or (age is None) != (home["datedDays"] == 0)
        or (
            age is not None
            and (type(age) is not int or not 0 <= age <= (AS_OF - date(2000, 1, 1)).days)
        )
        or (sitemap is not None and home["links"] != sitemap["links"])
    ):
        raise ValueError("Invalid homepage features or source")


@dataclass(frozen=True)
class Peer:
    landing: bool
    features: list[float | None]
    response: float
    actual: int


def training(homes: dict, sites: dict, *, features=design) -> dict[str, Peer]:
    """Give each site one vote. Older months can temper an exceptional November."""
    rows = {}
    for host, home in homes.items():
        site = sites[host]
        months = site["months"]
        if MONTH not in months:
            continue
        pv = months[MONTH]["pageviews"]
        values = [r["pageviews"] for m, r in months.items() if m <= MONTH]
        if not all(type(value) is int and value > 0 for value in values):
            raise ValueError("Expected positive whole-month PV")
        typical = exp(median(map(log, values)))
        rows[host] = Peer(*features(home, site.get("map")), sqrt(pv * typical), pv)
    if len({h.removeprefix("www.") for h in rows}) != len(rows):
        raise ValueError("Duplicate calibration domain")
    return rows


@dataclass(frozen=True)
class Fit:
    columns: np.ndarray
    center: np.ndarray
    lower: np.ndarray
    upper: np.ndarray
    beta: np.ndarray

    def predict(self, features: list) -> float:
        test = np.asarray(features, dtype=float)[self.columns]
        # Impute with training medians. Cap extrapolation in each fitted dimension.
        x = np.clip(np.nan_to_num(test - self.center), self.lower, self.upper)
        return exp(self.beta[0] + x @ self.beta[1:])


MIN_FEATURE_PEERS = 8


def fit(rows: list[Peer]) -> Fit:
    """Huber ridge on log PV, with an unpenalized intercept and a fixed log(1.8) cutoff."""
    if len(rows) < 3:
        raise ValueError("Not enough comparable sites")
    y = np.log([p.response for p in rows])
    x = np.array([p.features for p in rows], dtype=float)
    # Fewer than eight observations only support a group center. A sparse column
    # with fewer than three observations cannot reliably supply a median.
    supported = (np.isfinite(x).sum(axis=0) >= 3) & (len(rows) >= MIN_FEATURE_PEERS)
    x = x[:, supported]
    center = np.nanmedian(x, axis=0)
    x = np.nan_to_num(x - center)
    matrix = np.column_stack((np.ones(len(rows)), x))
    beta = np.r_[np.median(y), np.zeros(len(center))]
    penalty = np.diag([0.0] + [2.0] * len(center))
    for _ in range(48):
        errors = np.maximum(1e-12, np.abs(y - matrix @ beta))
        weights = np.minimum(1, log(1.8) / errors)
        updated = np.linalg.solve((matrix.T * weights) @ matrix + penalty, matrix.T @ (weights * y))
        if np.max(np.abs(updated - beta)) < 1e-8:
            beta = updated
            break
        beta = updated
    return Fit(supported, center, x.min(axis=0), x.max(axis=0), beta)


class Forecast:
    """Fit once per group or outer fold. The target never enters interval calibration."""

    def __init__(self, pool: dict[str, Peer], landing: bool, exclude: str = "", *, features=design):
        # Keep the original feature rule as the default for frozen V34 replays.
        self.features = features
        excluded = exclude.removeprefix("www.")
        self.hosts = {
            h.removeprefix("www.")
            for h, row in pool.items()
            if h.removeprefix("www.") != excluded and row.landing == landing
        }
        rows = [row for h, row in pool.items() if h.removeprefix("www.") in self.hosts]
        if len(self.hosts) != len(rows) or len(rows) < 4:
            raise ValueError("Need four distinct comparable websites")
        self.landing = landing
        self.model = fit(rows)
        self.folds = []
        for i, peer in enumerate(rows):
            other = fit(rows[:i] + rows[i + 1 :])
            # Use actual November counts to calibrate uncertainty. Smoothed
            # responses would hide shock months and make the band too narrow.
            ratio = other.predict(peer.features) / peer.actual
            self.folds.append((other, max(ratio, 1 / ratio)))

    def predict(self, host: str, home: dict, sitemap: dict | None = None) -> dict:
        if host.removeprefix("www.") in self.hosts:
            raise ValueError("Prediction overlaps its calibration pool")
        landing, x = self.features(home, sitemap)
        if landing != self.landing:
            raise ValueError("Mismatched homepage group")
        point = self.model.predict(x)
        lower, upper = [point], [point]
        for other, factor in self.folds:
            ref = other.predict(x)
            lower.append(ref / factor)
            upper.append(ref * factor)
        # Keep the most conservative leave-one-out endpoints. They are an
        # empirical reference, with no population or future coverage guarantee.
        result = dict(
            month=MONTH,
            sites=len(self.hosts),
            pages=sitemap["pages"] if sitemap else None,
            links=home["links"],
            datedDays=home["datedDays"],
            daysSince=home["daysSince"],
            external=home["external"],
            archive=home["archive"],
            group="sparse" if landing else "feed",
            estimate=round(point),
            low=max(1, int(min(lower))),
            high=ceil(max(upper)),
        )
        if sitemap and "topics" in sitemap:
            _, raw = self.features(home, without_alternates(sitemap))
            result.update(
                topics=sitemap["topics"],
                parents=sitemap["parents"],
                unadjusted=round(self.model.predict(raw)),
            )
        return result
