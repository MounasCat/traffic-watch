const day = 86_400_000;

// Require every expected timestamp in both windows. Missing rows do not mean zero.
export function comparePeriods(points, bucket, last) {
  if (!last || !["hour", "day"].includes(bucket)) return null;
  const step = bucket === "hour" ? day / 24 : day;
  const count = bucket === "hour" ? 24 : 7;
  const byTime = new Map(points.map(({ time, views }) => [time, views]));
  const totals = [0, 0];
  for (let offset = 0; offset < 2 * count; offset++) {
    const value = byTime.get(last.time - offset * step);
    if (!Number.isFinite(value)) return null;
    totals[Math.floor(offset / count)] += value;
  }
  const [current, previous] = totals;
  return {
    current,
    previous,
    percent: previous > 0 ? (100 * (current - previous)) / previous : null,
    end: last.time,
  };
}

export function rankSeries(history) {
  return (history ?? [])
    .map(({ date, rank }) => ({
      time: Date.parse(date + "T00:00:00Z"),
      views: rank,
    }))
    .reverse();
}
