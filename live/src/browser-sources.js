import { simpleAnalytics } from "./public-analytics.js";
import { selectReports } from "./report-order.js";
import { serviceResults } from "./service-providers.js";

function publicRequest(url, options) {
  const { cf, ...init } = options;
  return globalThis.fetch(url, {
    ...init,
    headers: { Accept: "application/json" },
    mode: "cors",
    credentials: "omit",
    referrerPolicy: "no-referrer",
  });
}

export async function browserPublicTraffic(report, fetcher = publicRequest) {
  const retries = (report.sources ?? []).filter(
    (item) =>
      (item.browser || item.source === "Simple Analytics") &&
      item.status === "unavailable",
  );
  if (!retries.length) return report;
  const names = retries.map(({ source }) => source);
  const primary = "Simple Analytics";
  const url = new URL(report.targetUrl ?? report.url);
  const [analytics, extras] = await Promise.all([
    names.includes(primary) ? simpleAnalytics(url, Date.now(), fetcher) : null,
    serviceResults(url, { fetcher, browserOnly: true, retrySources: names }),
  ]);
  const fresh = analytics
    ? [{ source: primary, ...analytics }, ...extras]
    : extras;
  const sources = report.sources.map((item) => {
    const update = fresh.find(({ source }) => source === item.source);
    return update ? { ...item, status: update.status } : item;
  });
  const existing =
    report.reports ?? (report.status === "ready" ? [report] : []);
  const reports = [...existing, ...fresh.map(({ report }) => report)];
  if (reports.some(Boolean))
    return selectReports({ ...report, sources }, reports);
  if (
    report.status === "retry" &&
    !sources.some((item) => item.status === "unavailable")
  ) {
    const previous = sources.find(
      (item) => item.source === "站点授权统计",
    )?.status;
    const status =
      previous === "waiting"
        ? "waiting"
        : sources.some((item) => item.source === "Wikimedia Pageviews")
          ? "missing"
          : "unconnected";
    return { ...report, status, sources };
  }
  return { ...report, sources };
}
