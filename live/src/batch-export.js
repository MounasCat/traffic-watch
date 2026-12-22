// An item can have several independent model scenarios. A blank value is
// intentional for a withheld point or an unavailable site. Zero remains zero.
export function snapshotRows(items) {
  const rows = [
    [
      "index",
      "host",
      "scope",
      "status",
      "basis",
      "model",
      "period",
      "start",
      "end",
      "pv",
      "low",
      "high",
      "flags",
      "reason",
      "source_url",
    ],
  ];
  items.forEach(
    ({ url, domain, status, observation, estimates, reason }, index) => {
      const home = new URL(url).hostname;
      const values = observation
        ? [observation]
        : estimates.length
          ? estimates
          : [null];
      for (const r of values) {
        rows.push([
          index,
          home,
          r?.hosts?.join(" ") ?? domain,
          status,
          r?.source ?? r?.basis,
          r?.model,
          r?.period.kind,
          r?.period.start,
          r?.period.end,
          r?.value,
          r?.low,
          r?.high,
          r?.flags?.join(" "),
          reason,
          r?.sourceUrl,
        ]);
      }
    },
  );
  return rows;
}
