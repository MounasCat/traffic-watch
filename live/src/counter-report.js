import counters from "./data/counter-snapshot.json" with { type: "json" };

export const counterHosts = Object.keys(counters.sites);

export function dailyCounter(url, now = Date.now()) {
  const key = url.hostname.replace(/^www\./, "");
  if (
    !Object.hasOwn(counters.sites, key) ||
    url.pathname !== "/" ||
    url.search ||
    !Number.isFinite(now) ||
    now < Date.parse("2026-12-17T00:00:00Z")
  )
    return null;
  const [code, rows] = counters.sites[key];
  const facts = rows
    .flatMap((values, i) =>
      values
        ? [
            {
              label: counters.days[i] + " · 浏览量",
              value: values[1],
              unit: "PV",
            },
          ]
        : [],
    )
    .reverse();
  if (!facts.length) return null;
  return {
    status: "ready",
    source: "TOPlist · 关联计数器",
    metric: "counter-days",
    sourceKind: "public-counter",
    url: url.origin + "/",
    measuredHost: key,
    sourceUrl: "https://www.toplist.cz/stat/" + code + "/rss/",
    asOf: counters.days[rows.findLastIndex(Boolean)],
    periodStart: counters.days[rows.findIndex(Boolean)],
    points: [],
    facts,
    note:
      "捷克当地自然日 · 计数器 " +
      code +
      "。榜单关联此域名，可能只覆盖部分页面或合并多个站点。固定快照，缺失日期不补零。",
  };
}
