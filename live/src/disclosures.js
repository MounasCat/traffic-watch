// Evidence belongs to a specific homepage and period. Never promote subsite counts.
import records from "./data/disclosures.json" with { type: "json" };

export const disclosures = records;
const byHost = new Map();
for (const r of records) {
  if (!byHost.has(r.host)) byHost.set(r.host, []);
  byHost.get(r.host).push(r);
}
for (const rows of byHost.values()) {
  rows.sort((a, b) => {
    // Prefer whole-month observations to a single example day in that month.
    const month = (r) => r.period.replace(/^(\d{4}-\d\d)-\d\d$/, "$1");
    return (
      month(b).localeCompare(month(a)) ||
      a.period.length - b.period.length ||
      Number(a.metric === "日均 UV") - Number(b.metric === "日均 UV")
    );
  });
}
export const evidenceHosts = [...byHost.keys()];
export const sourceUrl = (r) => r.url + (r.page ? "#page=" + r.page : "");
export function homepage(url) {
  if (
    !["http:", "https:"].includes(url.protocol) ||
    url.port ||
    url.username ||
    url.password ||
    url.pathname !== "/" ||
    url.search
  )
    return null;
  const host = url.hostname.replace(/^www\./, "");
  if (
    host !== url.hostname &&
    host !== "teach.ustc.edu.cn" &&
    !/^[^.]+\.(?:edu\.cn|com\.cn|com|net)$/.test(host)
  )
    return null;
  return host;
}
export function evidenceFor(url) {
  return byHost.get(homepage(url)) ?? [];
}
export function branchesFor(url) {
  const h = homepage(url);
  if (!h || !/^(?:[\w-]+\.edu\.cn|ifeng\.com)$/.test(h)) return [];
  return evidenceHosts
    .filter((name) => name.endsWith("." + h))
    .map((name) => byHost.get(name)[0]);
}
export const caution = (rows) => {
  if (rows[0].period === "未注明统计期")
    return rows.length > 1
      ? "两份材料未注明统计期，数字不一致。保留两种说法，不合并或取平均。"
      : "网站自述未注明统计期，不能据此判断近期流量。";
  if (rows[0].kind === "学校年报")
    return "仅覆盖所列主页或栏目。人次、累计值和页面浏览量分开记录，单日样本不另加到当月。";
  return "历史披露，UV 表示独立访客，PV 表示页面浏览量。不可用作当前流量。";
};
export function disclosureReport(url) {
  const rows = evidenceFor(url);
  if (!rows.length) return null;
  const first = rows[0];
  const concurrent = rows.filter((r) => r.period === first.period);
  const conflict = concurrent.some((r) => r.url !== first.url);
  return {
    status: "ready",
    metric: "disclosure",
    source: conflict
      ? "网站自述 · 口径待核对"
      : first.name + " · " + first.kind,
    sourceKind: "public-analytics",
    measuredHost: first.host,
    url: url.origin + "/",
    sourceUrl: conflict ? null : sourceUrl(first),
    facts: concurrent.map((r) => ({
      label: r.scope + " · " + r.metric,
      value: r.value,
      unit: r.period,
    })),
    note: caution(rows),
    points: [],
  };
}
