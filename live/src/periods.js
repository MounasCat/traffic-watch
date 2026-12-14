const day = 86400000;
export const isoDay = (time) => new Date(time).toISOString().slice(0, 10);
export const changePercent = (value, prior) =>
  Number.isFinite(value) && prior > 0 ? (100 * (value - prior)) / prior : null;
export function signedPercent(value) {
  if (value == null) return "—";
  return (value > 0 ? "+" : "") + value.toFixed(1) + "%";
}

export function withYearChange(rows) {
  const pv = new Map(rows.map((r) => [r.site + "/" + r.year, r.pv]));
  return rows.map((r) => {
    const previous = pv.get(r.site + "/" + (r.year - 1));
    return { ...r, previous, change: changePercent(r.pv, previous) };
  });
}

export function seriesFor(annual, dap) {
  const years = (annual?.years ?? [])
    .map(([year, views, uv, , sourceUrl, site]) => ({
      time: Date.UTC(year, 11, 31),
      views,
      uv,
      sourceUrl,
      site,
    }))
    .sort((a, b) => a.time - b.time);
  const windows =
    dap?.windows ??
    (dap
      ? [
          {
            end: dap.asOf,
            start: dap.periodStart,
            visits: dap.facts[0].value,
            views: dap.facts[1].value,
          },
        ]
      : []);
  const rolling = windows.map((w) => ({ ...w, time: Date.parse(w.end) }));
  return {
    years,
    rolling,
    sessions: rolling.map((p) => ({ ...p, views: p.visits })),
  };
}

// Prefer an observed traffic series with a shared date. Preserve actual gaps.
export function timeline(rows, metric) {
  const counts = new Map();
  for (const row of rows) {
    for (const t of new Set(row[metric].map((p) => p.time)))
      counts.set(t, (counts.get(t) ?? 0) + 1);
  }
  const times = [...counts.keys()].sort((a, b) => a - b);
  const coverage = Math.max(0, ...counts.values());
  return {
    times,
    coverage,
    selected: times.findLast((t) => counts.get(t) === coverage),
  };
}
export function bestMetric(rows) {
  for (const key of ["daily", "rolling", "years", "history"]) {
    if (timeline(rows, key).coverage >= 2) return key;
  }
  return (
    ["daily", "rolling", "years", "history"].find((k) =>
      rows.some((r) => r[k].length),
    ) ?? "history"
  );
}

export function periodChange(points, annual = false) {
  const latest = points.at(-1);
  if (!latest) return null;
  const date = annual
    ? Date.UTC(new Date(latest.time).getUTCFullYear() - 1, 11, 31)
    : latest.time - 30 * day;
  const previous = points.find(
    (p) => p.time === date && (!annual || p.site === latest.site),
  );
  return changePercent(latest.views, previous?.views);
}

export function isCurrent(time, now, annual = false) {
  if (!Number.isFinite(time) || time > now) return false;
  if (annual)
    return (
      new Date(time).getUTCFullYear() ===
      new Date(now + day / 3).getUTCFullYear() - 1
    );
  return Math.floor(now / day) - Math.floor(time / day) <= 3;
}
