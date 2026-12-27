"""Experimental V40 adjustment using only the existing homepage and sitemap.

Selected after comparing historical outcomes. Keep the V37 estimate primary
and expose this as a named research comparison until new reports are available.
"""

from math import expm1, log1p

from . import cold_cadence

MODEL = "v40-activity"


def adjust(sparse, values, context):
    """Transform the five existing axes without changing feature availability."""
    x = values.copy()
    if sparse:
        return x

    if x[0] is not None:
        # This is a size proxy, not a unique URL count. The sitemap and visible
        # navigation can overlap. Keep V37's translation-adjusted map volume.
        links = round(expm1(x[2]))
        x[0] = log1p(expm1(x[0]) + links)

    # A pseudocount dampens the effect of the first outbound domain. Give
    # deep links half weight, as in V38. A link is not a measured referral.
    x[3] = log1p(1 + context.roots + context.paths / 2)
    # Age and the weight of recent dates come from the same timestamps.
    # Use one envelope to limit double counting in the five-axis design.
    x[4] = max(x[4], log1p(context.recent_mass))
    return x


def forecast(host, home, snapshot, record, *, exclude=()):
    return cold_cadence.forecast(host, home, snapshot, record, exclude=exclude, transform=adjust)
