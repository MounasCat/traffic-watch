import { graphLink } from "./domestic-links.js";
import extension from "./data/portal-extension.json" with { type: "json" };
import original from "./data/domestic.json" with { type: "json" };
import verification from "./data/cn-verification.json" with { type: "json" };
import additional from "./data/cn-additional.json" with { type: "json" };
import reviewed from "./data/cn-reviewed.json" with { type: "json" };
import growth from "./data/annual-growth.json" with { type: "json" };

// Preserve the frozen estimates for auditing, including when a query has no D1 result.
export function priorForecasts() {
  const forecasts = { ...extension.forecasts, ...original.forecasts };
  for (const [host, item] of Object.entries(growth.forecasts)) {
    const prior = forecasts[host];
    if (
      prior?.site === item.site &&
      prior.year === item.year &&
      prior.estimate === item.baseline
    )
      forecasts[host] = { ...item, group: "portal", check: "growth" };
  }
  for (const row of [...verification, ...additional]) {
    const h = row.host.replace(/^www\./, "");
    if (forecasts[h]?.year <= row.year) delete forecasts[h];
  }
  return forecasts;
}

const forecasts = priorForecasts();
for (const row of reviewed) {
  const h = row.host.replace(/^www\./, "");
  if (forecasts[h]?.year <= row.year) delete forecasts[h];
}
export const snapshot = {
  ...original,
  catalog: { ...extension.catalog, ...original.catalog },
  forecasts,
};
const key = (url) => url.hostname.replace(/^www\./, "");
const exact = (table, name) =>
  Object.hasOwn(table, name) ? table[name] : null;
export function localScope(url) {
  return url.hostname.endsWith(".cn") || !!exact(snapshot.catalog, key(url));
}

function classify(url, annual) {
  if (annual?.metric === "annual-pv") {
    const [year, , , , link, , name, category = "政府门户"] = annual.years[0];
    return { category, evidence: year + " 年报 · " + name, link };
  }
  if (annual?.metric === "campus-annual")
    return {
      category: "高等教育",
      evidence: "高校信息公开年报",
      link: annual.sourceUrl,
    };
  const entry = exact(snapshot.catalog, key(url));
  if (entry) {
    const [category, slug] = entry;
    return {
      category,
      evidence: "站长之家分类目录 · " + snapshot.date,
      link: "https://top.chinaz.com/hangye/index_" + slug + ".html",
    };
  }
  for (const [suffix, category] of [
    [".gov.cn", "政务机构"],
    [".edu.cn", "教育机构"],
    [".ac.cn", "科研机构"],
  ]) {
    if (url.hostname.endsWith(suffix))
      return { category, evidence: suffix + " 域名后缀 · 初步判断" };
  }
  return url.hostname.endsWith(".cn")
    ? { category: "行业待确认", evidence: "暂无匹配的分类记录" }
    : null;
}

// Estimates are frozen by vintage. A later disclosure, a revised PV or a new
// site identity invalidates the projection. References-only requests may not
// know about a new disclosure yet and must never speculate.
export function profileFor(url, annual, { referencesOnly = false } = {}) {
  const profile = classify(url, annual);
  if (!profile) return null;
  if (url.pathname !== "/" || url.search)
    return { ...profile, note: "分类适用于网站。单页浏览量需页面级统计。" };
  if (referencesOnly) return profile;
  const forecast = exact(snapshot.forecasts, key(url));
  const row = annual?.years?.[0];
  if (forecast?.site) {
    if (
      row &&
      row[0] === forecast.year - 1 &&
      row[1] === (forecast.baseline ?? forecast.estimate) &&
      row[5] === forecast.site
    )
      return { ...profile, forecast };
  } else if (forecast && (!row || row[0] < forecast.year)) {
    const { estimate, ...range } = forecast;
    const [category, slug] = snapshot.catalog[key(url)];
    return {
      category: forecast.group === "city" ? "地市级政府门户" : "县区级政府门户",
      evidence: category + "目录与行政区划匹配",
      link: "https://top.chinaz.com/hangye/index_" + slug + ".html",
      forecast: forecast.group === "county" ? range : forecast,
    };
  }
  if (annual) return profile;
  return { ...profile, note: "缺少同口径的年度样本，暂不估算全年 PV。" };
}

export function portalEstimate(url, profile) {
  const f = profile?.forecast;
  if (!f || f.site) return null;
  return {
    status: "ready",
    metric: "annual-estimate",
    sourceKind: "estimate",
    source: "政务门户模型",
    measuredHost: url.hostname,
    url: url.href,
    sourceUrl: graphLink,
    asOf: f.year + "-12-31",
    periodStart: f.year + "-01-01",
    points: [],
  };
}
