"""Event-level scoring for contiguous alert runs and labeled windows."""

import numpy as np


def evaluate_events(epochs, alerts, windows, boundary):
    """Count complete labeled windows, excluding all labels from false-alert scoring."""
    alerts = np.asarray(alerts, dtype=bool)
    nominal = np.arange(len(epochs)) >= boundary
    total = 0
    delays = []
    for start, end in windows:
        window = (epochs >= start) & (epochs <= end)
        nominal &= ~window
        if start < epochs[boundary] or end > epochs[-1] or not np.any(window):
            continue
        total += 1
        hits = epochs[window & alerts]
        if hits.size:
            delays.append(float(hits[0] - start) / 60.0)
    false_alerts = nominal & alerts
    false_events = int(np.count_nonzero(false_alerts & ~np.r_[False, false_alerts[:-1]]))
    return {
        "events": total,
        "delays": delays,
        "false_events": false_events,
        "nominal_points": int(np.count_nonzero(nominal)),
    }


def summarize(results):
    events = sum(item["events"] for item in results)
    delays = [delay for item in results for delay in item["delays"]]
    false_events = sum(item["false_events"] for item in results)
    nominal_points = sum(item["nominal_points"] for item in results)
    return {
        "events": events,
        "detected": len(delays),
        "recall": round(len(delays) / events, 4) if events else None,
        "false_events": false_events,
        "nominal_points": nominal_points,
        "false_per_1000": round(1000 * false_events / nominal_points, 2)
        if nominal_points
        else None,
        "delay_minutes": round(float(np.median(delays)), 2) if delays else None,
    }
