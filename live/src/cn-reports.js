import reports from "./data/cn-portals.json" with { type: "json" };
import verification from "./data/cn-verification.json" with { type: "json" };
import supplemental from "./data/cn-supplement.json" with { type: "json" };
import additional from "./data/cn-additional.json" with { type: "json" };
import reviewed from "./data/cn-reviewed.json" with { type: "json" };

const supplement = [
  ...supplemental,
  ...verification,
  ...additional,
  ...reviewed,
];

export function annualRows(host) {
  const key = host.replace(/^www\./, "");
  if (!/^[a-z0-9.-]+\.gov\.cn$/.test(key)) return [];
  const items = [...(reports[key] ?? []), ...(reports["www." + key] ?? [])];
  for (const r of supplement)
    if (r.host.replace(/^www\./, "") === key)
      items.push([
        r.year,
        r.pv,
        r.uv,
        r.posts,
        r.url,
        r.site,
        r.name,
        r.sector ?? "政府门户",
      ]);
  return items.sort((a, b) => b[0] - a[0]);
}

export function annualReport(url, years = annualRows(url.hostname)) {
  if (!years.length) return null;
  const [year, pv, uv, posts, sourceUrl, site, name, sector = "政府门户"] =
    years[0];
  return {
    status: "ready",
    source: "中国政府网站年报",
    metric: "annual-pv",
    sourceKind: "public-analytics",
    measuredHost: url.hostname,
    url: url.origin + "/",
    sourceUrl,
    asOf: year + "-12-31",
    periodStart: year + "-01-01",
    facts: [
      { label: year + " 年浏览量", value: pv, unit: "PV" },
      { label: "独立用户访问总量", value: uv, unit: "个" },
      ...(posts == null
        ? []
        : [{ label: "信息发布量", value: posts, unit: "条" }]),
    ],
    note:
      (url.pathname !== "/" || url.search
        ? "全站年报，无法据此判断当前页面的浏览量。"
        : "") +
      name +
      " · 网站标识码 " +
      site +
      " · " +
      sector +
      "。全年网站统计，独立用户按日去重。各年统计范围可能变化。",
    points: [],
    years,
  };
}

export function benchmarkIndex() {
  return Object.entries(reports).flatMap(([host, rows]) =>
    rows.map(([year, pv, uv, posts, url, site, name, sector = "政府门户"]) => ({
      host,
      year,
      pv,
      uv,
      posts,
      url,
      site,
      name,
      sector,
    })),
  );
}

export function annualIndex() {
  return benchmarkIndex().concat(
    supplement.map((r) => ({ ...r, sector: r.sector ?? "政府门户" })),
  );
}

// A new annual disclosure for a known department retains its reviewed classification.
const sectors = new Map(annualIndex().map((r) => [r.site, r.sector]));
export const sectorFor = (site) => sectors.get(site) ?? "政府门户";

// New observations never modify the reproducible benchmark bundled above.
export async function annualReportFor(db, url) {
  if (!url.hostname.endsWith(".gov.cn")) return null;
  const key = url.hostname.replace(/^www\./, "");
  const extra = await db
    .prepare("SELECT * FROM cn_extra WHERE host IN (?,?)")
    .bind(key, "www." + key)
    .all?.();
  const rows = annualRows(url.hostname);
  for (const r of extra?.results ?? []) {
    if (!rows.some(([year]) => year === r.year))
      rows.push([
        r.year,
        r.pv,
        r.uv,
        r.posts,
        r.url,
        r.site,
        r.name,
        sectorFor(r.site),
      ]);
  }
  return annualReport(
    url,
    rows.sort((a, b) => b[0] - a[0]),
  );
}

export async function annualIndexFor(db) {
  const base = annualIndex();
  const seen = new Set(base.map((r) => r.site + "/" + r.year));
  const { results } = await db.prepare("SELECT * FROM cn_extra").all();
  return base.concat(
    results
      .filter((r) => !seen.has(r.site + "/" + r.year))
      .map((r) => ({ ...r, sector: sectorFor(r.site) })),
  );
}
