"""Combine two already available positive PV estimates without extra requests."""

from math import isqrt

MODEL = "v42-combined"


def point(posts: int | None, citations: int | None) -> int | None:
    """Nearest whole geometric mean. Do not invent a missing model output."""
    if any(type(p) is not int or p <= 0 for p in (posts, citations) if p is not None):
        raise ValueError("Expected whole positive PV estimates")
    if posts is None or citations is None:
        return None
    # sqrt(n) exceeds floor(sqrt(n)) + 0.5 exactly when n > r*r + r
    # for integer n. No float rounding at the strict error threshold.
    product = posts * citations
    r = isqrt(product)
    return r + (product > r * (r + 1))
