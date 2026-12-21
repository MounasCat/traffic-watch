import study from "./data/cn-sites.json" with { type: "json" };

const lookup = new Map(
  study.sites.map((site) => [site.base.replace(/^https:/, ""), site]),
);
// These are observed redirects, not a rule to inherit a parent site's counts.
lookup.set("//asktug.com/", lookup.get("//pingkai.cn/tidbcommunity/forum/"));
lookup.set("//www.askemq.com/", lookup.get("//askemq.com/"));
export const forumAddresses = [...lookup.keys()].map((s) => s.slice(2, -1));
export function communityReport(url) {
  if (
    !["http:", "https:"].includes(url.protocol) ||
    url.username ||
    url.password ||
    url.port ||
    url.search ||
    url.hash
  )
    return null;
  const key = "//" + url.hostname + url.pathname;
  const row = lookup.get(key.endsWith("/") ? key : key + "/");
  if (!row) return null;
  return {
    status: "ready",
    metric: "forum-counts",
    source: row.name + " · 社区公开统计",
    sourceKind: "public-analytics",
    url: url.href,
    sourceUrl: row.base + "about.json",
    measuredHost: row.host,
    points: [],
    facts: [
      { label: "30 天活跃用户", value: row.active, unit: "账号" },
      { label: "公开新主题样本", value: row.visible, unit: "篇" },
      { label: "样本累计浏览", value: row.views, unit: "次" },
    ],
    note:
      "2026 年 12 月 22 日（北京时间）快照。活跃账号按社区近 30 天统计。浏览次数只合计 11 月 21 日至 12 月 20 日发布的可见主题，截至采集时累计，不能当作全站月度 PV。" +
      (row.group === "campus" ? "仅限学生协会论坛。" : ""),
  };
}
