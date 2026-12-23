import { dashboardPath } from "../dashboard-path.js";
import { english, ui } from "../locale.js";
import { trafficTarget } from "../traffic.js";
import { isoDay } from "../periods.js";

export function normalizeSites(values) {
  const unique = new Set(values.map((value) => trafficTarget(value).href));
  if (unique.size < 2 || unique.size > 4)
    throw new Error(ui("请输入 2 至 4 个不同的网址。"));
  return [...unique];
}

const metrics = ["daily", "history", "years", "rolling", "sessions"];
export function comparisonPath(urls, metric, time, inEnglish = english) {
  const params = new URLSearchParams();
  for (const address of normalizeSites(urls)) {
    const url = new URL(address);
    params.append(
      "site",
      url.protocol === "https:" && url.pathname === "/"
        ? url.hostname
        : url.href,
    );
  }
  if (metrics.includes(metric)) params.set("metric", metric);
  if (Number.isFinite(time)) params.set("date", isoDay(time));
  return dashboardPath("/#compare?" + params, inEnglish);
}
export function readComparison(hash) {
  if (!hash.startsWith("#compare?")) return null;
  if (hash.length > 8500) throw Error(ui("对比链接过长。"));
  const params = new URLSearchParams(hash.slice(9));
  const sites = params.getAll("site");
  if (sites.length > 4) throw Error(ui("最多对比 4 个网址。"));
  const metric = params.get("metric"),
    date = params.get("date");
  const time = Date.parse(date);
  return {
    urls: normalizeSites(sites),
    metric: metrics.includes(metric) ? metric : null,
    time: Number.isFinite(time) && isoDay(time) === date ? time : undefined,
  };
}
