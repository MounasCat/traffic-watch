import { sourceLabel } from "../report-copy.js";
import { ui } from "../locale.js";
import { seriesFor, isoDay, isCurrent, periodChange } from "../periods.js";
import { rankSeries, comparePeriods } from "../comparison.js";

const day = 86400000;
export function weekDelta(points, rank) {
  const latest = points.at(-1);
  if (!latest) return null;
  if (rank) {
    const previous = points.find(
      (point) => point.time === latest.time - 7 * day,
    );
    return previous ? previous.views - latest.views : null;
  }
  return comparePeriods(points, "day", latest)?.percent ?? null;
}

function daily(report) {
  if (!report) return [];
  if (report.bucket === "day")
    return report.points.filter((p) => p.time <= report.summary.last?.time);
  if (report.bucket !== "hour") return [];
  const days = new Map();
  for (const point of report.points) {
    if (point.time > report.summary.last?.time) continue;
    const time = Math.floor(point.time / day) * day;
    const row = days.get(time) ?? { time, views: 0, count: 0 };
    row.views += point.views;
    row.count++;
    days.set(time, row);
  }
  return [...days.values()].filter((row) => row.count === 24);
}

export function siteSummary(url, data) {
  const reports = data?.reports ?? [];
  const rank = reports.find((row) => row.metric === "rank");
  const traffic = reports.find(
    (row) => row.metric === "pageviews" && row.points.length,
  );
  const annual = reports.find((row) => row.metric === "annual-pv");
  const dap = reports.find((row) => row.source === "美国 DAP");
  const links = reports.find((row) => row.metric === "backlinks");
  return {
    url,
    ...seriesFor(annual, dap),
    dapEnd: dap?.datasetEnd,
    name: new URL(url).hostname,
    rankHost: rank?.measuredHost,
    rank: rank?.listing.rank,
    date: rank?.listing.date,
    history: rankSeries(rank?.listing.history ?? (rank ? [rank.listing] : [])),
    daily: daily(traffic),
    source: sourceLabel(traffic?.source),
    trafficHost: traffic?.measuredHost ?? traffic?.url,
    visits: dap?.facts[0]?.value,
    pv: dap?.facts[1]?.value,
    period: dap?.asOf,
    links: links?.facts[0]?.value,
    linksDate: links?.asOf,
    linksHost: links?.measuredHost,
    failed: !data || data.status === "retry",
  };
}

export function watchReading(row, now = Date.now()) {
  const daily = row.daily.at(-1);
  const window = row.rolling.at(-1);
  const annual = row.years.at(-1);
  if (daily) {
    const byDate = new Map(row.daily.map((p) => [p.time, p.views]));
    const week = Array.from({ length: 7 }, (_, i) =>
      byDate.get(daily.time - day * i),
    );
    const full = week.every(Number.isFinite);
    return {
      label: full ? ui("近 7 天 PV") : ui("最新日 PV"),
      end: isoDay(daily.time),
      value: full ? week.reduce((sum, n) => sum + n, 0) : daily.views,
      source: row.source,
      change: weekDelta(row.daily, false),
      basis: ui("较前 7 天"),
      fresh: isCurrent(daily.time, now),
    };
  }
  if (window)
    return {
      label: ui("30 天 PV"),
      end: window.end,
      value: window.views,
      source: ui("美国 DAP"),
      change: periodChange(row.rolling),
      basis: ui("较前 30 天"),
      fresh:
        (!row.dapEnd || window.end === row.dapEnd) &&
        isCurrent(window.time, now),
    };
  if (annual)
    return {
      label: ui("年度 PV"),
      end: isoDay(annual.time),
      value: annual.views,
      source: ui("中国政府网站年报"),
      change: periodChange(row.years, true),
      basis: ui("同比"),
      fresh: isCurrent(annual.time, now, true),
    };
  return null;
}

export function dropAlert(change, limit, fresh) {
  return Boolean(
    fresh &&
      Number.isFinite(change) &&
      Number(limit) > 0 &&
      change <= -Number(limit),
  );
}
