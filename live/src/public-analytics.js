import { summarize } from "./traffic.js";

const DAY = 86_400_000;
const simpleOrigin = "https://dashboard.simpleanalytics.com";
const simpleEndpoints = [simpleOrigin, "https://simpleanalytics.com"];
const dateStamp = (time) => new Date(time).toISOString().slice(0, 10);

function series(rows, dateKey, valueKey, datePattern) {
  const values = new Map();
  for (const row of Array.isArray(rows) ? rows : []) {
    const date = row?.[dateKey];
    const value = row?.[valueKey];
    if (
      typeof date !== "string" ||
      !datePattern.test(date) ||
      !Number.isFinite(value) ||
      value < 0
    )
      continue;
    const normalized = date.length === 7 ? date + "-01" : date;
    const time = Date.parse(`${normalized}T00:00:00Z`);
    if (Number.isFinite(time)) values.set(time, { time, views: value });
  }
  return [...values.values()].sort((a, b) => a.time - b.time);
}

export const publicDays = (data) =>
  series(data?.histogram, "date", "pageviews", /^\d{4}-\d{2}-\d{2}$/);
export const estimatedMonths = (data) =>
  series(data?.visits, "date", "visits", /^\d{4}-\d{2}(?:-01)?$/);

export async function requestJson(fetcher, url, settings) {
  try {
    const response = await fetcher(url.href, {
      headers: {
        Accept: "application/json",
        "User-Agent": "TrafficWatchPortfolio/5.0 (public analytics dashboard)",
      },
      signal: AbortSignal.timeout(4200),
      ...settings,
      ...(settings?.headers?.Authorization ||
      [...url.searchParams.keys()].some((key) =>
        ["api_key", "access_token", "key"].includes(key),
      )
        ? { redirect: "manual" }
        : {}),
    });
    if (
      response.status === 404 ||
      (response.status === 401 && simpleEndpoints.includes(url.origin))
    )
      return { status: "missing" };
    if (!response.ok) {
      console.warn(
        "Traffic provider HTTP failure",
        url.hostname,
        response.status,
      );
      return { status: "unavailable", upstreamStatus: response.status };
    }
    return { status: "ready", data: await response.json() };
  } catch (error) {
    return { status: "unavailable", requestError: error?.name ?? "Error" };
  }
}

export async function simpleAnalytics(url, now, fetcher) {
  const host = url.hostname;
  const candidates = host.startsWith("www.") ? [host, host.slice(4)] : [host];
  const results = await Promise.all(
    candidates.map(async (candidate) => {
      const search = new URLSearchParams({
        version: "6",
        fields: "pageviews,histogram",
        info: "false",
        start: dateStamp(now - 30 * DAY),
        end: dateStamp(now - DAY),
      }).toString();
      let result;
      for (const origin of simpleEndpoints) {
        const api = new URL(`/${candidate}.json?${search}`, origin);
        result = await requestJson(fetcher, api, {});
        if (result.status !== "unavailable") break;
      }
      return { candidate, result };
    }),
  );
  for (const { candidate, result } of results) {
    if (result.status !== "ready" || result.data?.ok !== true) continue;
    if (result.data.hostname !== candidate) continue;
    const points = publicDays(result.data);
    if (!points.length) continue;
    return {
      status: "ready",
      report: {
        status: "ready",
        url: `${url.origin}/`,
        metric: "pageviews",
        bucket: "day",
        source: "Simple Analytics",
        sourceKind: "public-analytics",
        measuredHost: candidate,
        sourceUrl: `${simpleOrigin}/${candidate}`,
        sourceTimezone: result.data.timezone || "UTC",
        points,
        summary: summarize(points, "day", now),
      },
    };
  }
  return {
    status: results.some(({ result }) => result.status === "unavailable")
      ? "unavailable"
      : "missing",
  };
}
