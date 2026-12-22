// This is the public wire format. Copy individual fields, never the internal
// report or provider response: UI state and upstream diagnostics are private.
function lastAnomaly({ metric, summary }) {
  // The last point may be the current, incomplete hour. The detector compares
  // the last *completed* bucket only, and only a PV series can trigger it.
  if (metric !== "pageviews" || !summary?.anomaly || !summary.last) return null;
  const { direction, center, lower, upper, historical } = summary.anomaly;
  return {
    time: summary.last.time,
    direction,
    center,
    lower,
    upper,
    historical,
  };
}

function publicReport(report, forecast) {
  const listing = report.listing;
  const facts = (report.facts ?? []).map(({ label, value, unit }) => ({
    label,
    value,
    unit: unit ?? "",
  }));
  if (report.metric === "annual-estimate" && forecast) {
    if (forecast.estimate != null)
      facts.push({ label: "估算浏览量", value: forecast.estimate, unit: "PV" });
    facts.push(
      { label: "参考下限", value: forecast.lower, unit: "PV" },
      { label: "参考上限", value: forecast.upper, unit: "PV" },
    );
  }
  return {
    metric: report.metric,
    source: report.source,
    sourceKind: report.sourceKind,
    sourceUrl: report.sourceUrl ?? null,
    url: report.url,
    measuredHost:
      report.measuredHost ?? report.host ?? new URL(report.url).hostname,
    periodStart: report.periodStart ?? null,
    asOf: report.asOf ?? listing?.date ?? null,
    bucket: report.bucket ?? null,
    timezone: report.sourceTimezone ?? null,
    // Internal providers call the value "views" even for visits and downloads.
    // Consumers use metric and bucket to interpret each independent series.
    points: (report.points ?? []).map(({ time, views }) => ({
      time,
      value: views,
    })),
    facts,
    note: report.note ?? null,
    anomaly: lastAnomaly(report),
    years: (report.years ?? []).map(
      ([year, pageviews, uv, posts, sourceUrl, site]) => ({
        year,
        pageviews,
        uv,
        posts: posts ?? null,
        sourceUrl,
        site,
      }),
    ),
    ranking: listing
      ? {
          rank: listing.rank,
          date: listing.date,
          coverage: listing.coverage,
          history: (listing.history ?? []).map(({ date, rank }) => ({
            date,
            rank,
          })),
        }
      : null,
    windows: (report.windows ?? []).map(({ start, end, visits, views }) => ({
      start,
      end,
      visits,
      pageviews: views,
    })),
  };
}

export function trafficResponse(result, scope) {
  const sources = result.sources.map(({ source, status }) => ({
    source,
    status,
  }));
  const reports = result.reports.map((r) =>
    publicReport(r, result.profile?.forecast),
  );
  const failed = sources.some((s) => s.status === "unavailable");
  // Disabled providers and a lack of data are normal outcomes, not outages.
  let status = reports.length ? "ready" : "empty";
  if (failed) status = reports.length ? "partial" : "unavailable";
  return { url: result.targetUrl, scope, status, reports, sources };
}
