"""A small-site sensitivity check for undated product and documentation pages.

HTML navigation can be absent when a client renders the main action. This
experiment uses sitemap volume and two intercepts instead. It never replaces
the pre-registered V37 prediction or uses a host's analytics as a feature.
"""

import re
from hashlib import sha256
from math import exp, log

import numpy as np
from lxml import html

from . import cold_reference, small_capacity
from .small_site import validate_home

_PURPOSE = re.compile(
    r"下载|软件|工具|官方文档|开发文档|开发者文档|使用文档|使用手册|"
    r"(?<![a-z])(?:download(?:s)?|documentation|developer guide|api reference|"
    r"software|installer|online tool)(?![a-z])",
    re.I,
)


def evidence(raw, home):
    """Use an explicit title/description signal only, without executing scripts."""
    if len(raw) > 4_000_000 or sha256(raw).hexdigest() != home["homeSha256"]:
        raise ValueError("Missing or mismatched homepage")
    tree = html.document_fromstring(raw, parser=html.HTMLParser(encoding="utf-8", no_network=True))
    prose = tree.xpath("//head/title/text() | //head/meta[@name='description']/@content")
    return any(_PURPOSE.search(value) for value in prose)


def fit(pool, target):
    """Fit a common size effect with different levels for feeds and sparse sites.

    Use the same log loss threshold and slope penalty as the structural model.
    A single shared slope keeps four sparse maps from fitting their own trend.
    Imputation would conflate a missing map and a small site. Omit missing
    maps from this diagnostic, and cap extrapolation at the observed endpoints.
    """
    rows = [p for p in pool.values() if p.features[0] is not None]
    sparse = sum(p.landing for p in rows)
    if sparse < 3 or len(rows) - sparse < 8:
        return None
    y = np.log([p.response for p in rows])
    group = np.array([p.landing for p in rows], dtype=bool)
    size = np.array([p.features[0] for p in rows])
    center = np.median(size)
    x = np.column_stack((~group, group, size - center))
    beta = np.array([np.median(y[~group]), np.median(y[group]), 0.0])
    penalty = np.diag([0.0, 0.0, 2.0])
    for _ in range(48):
        residual = np.maximum(1e-12, np.abs(y - x @ beta))
        w = np.minimum(1, log(1.8) / residual)
        updated = np.linalg.solve((x.T * w) @ x + penalty, x.T @ (w * y))
        change = np.max(np.abs(updated - beta))
        beta = updated
        if change < 1e-8:
            break
    bounded = float(np.clip(target, size.min(), size.max()))
    return dict(
        estimate=max(1, round(exp(beta[1] + beta[2] * (bounded - center)))),
        maps=len(rows),
        sparseMaps=sparse,
        capped=bool(bounded != target),
    )


def forecast(host, home, snapshot, purpose, *, exclude=()):
    """Use a product-specific point solely as a separately scored experiment."""
    if type(purpose) is not bool:
        raise ValueError("Expected a product title or description flag")
    if not purpose or not snapshot or home["archive"] or home["datedDays"]:
        return None
    validate_home(home, home["homeSha256"], snapshot)
    _, features = small_capacity.features(home, snapshot)
    return fit(cold_reference.peers(host, exclude=exclude), features[0])
