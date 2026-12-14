import portals from "./data/cn-portals.json" with { type: "json" };

export function annualRows(host) {
  const key = host.replace(/^www\./, "");
  if (!/^[a-z0-9.-]+\.gov\.cn$/.test(key)) return [];
  const items = [...(portals[key] ?? []), ...(portals["www." + key] ?? [])];
  return items.sort((a, b) => b[0] - a[0]);
}

export function annualReport(url, years = annualRows(url.hostname)) {
  if (!years.length) return null;
  const [year, pv, uv, posts, sourceUrl, site, name] = years[0];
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
      name +
      " · 网站标识码 " +
      site +
      "。全年门户统计，独立用户按日去重。各年统计范围可能变化。",
    points: [],
    years,
  };
}

export function annualIndex() {
  return Object.entries(portals).flatMap(([host, rows]) =>
    rows.map(([year, pv, uv, posts, url, site, name]) => ({
      host,
      year,
      pv,
      uv,
      posts,
      url,
      site,
      name,
    })),
  );
}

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
      rows.push([r.year, r.pv, r.uv, r.posts, r.url, r.site, r.name]);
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
  return base.concat(results.filter((r) => !seen.has(r.site + "/" + r.year)));
}
