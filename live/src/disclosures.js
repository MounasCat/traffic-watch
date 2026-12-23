// Evidence belongs to a specific homepage and period. Never promote subsite counts.
import portals from "./data/portal-months.json" with { type: "json" };
import records from "./data/disclosures.json" with { type: "json" };
import external from "./data/cn-external.json" with { type: "json" };
import extra from "./data/cn-extra-months.json" with { type: "json" };
import history from "./data/cn-history.json" with { type: "json" };
import months from "./data/cn-months.json" with { type: "json" };

import verified from "./data/cn-verified.json" with { type: "json" };

const counters = [
  ...verified.rows,
  ...months.rows,
  ...external.rows,
  ...extra.rows,
  ...history.rows,
];
export const disclosures = [...records, ...counters];
const exact = new Map(counters.flatMap((r) => r.hosts.map((h) => [h, r.host])));
const byHost = new Map();
for (const r of disclosures) {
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
  if (exact.has(url.hostname)) return exact.get(url.hostname);
  const host = url.hostname.replace(/^www\./, "");
  if (exact.has(host)) return null;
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
  if (rows[0].hosts)
    return (
      "北京时间完整自然月，统计范围为 " +
      rows[0].hosts.join("、") +
      " 的公开计数器。未安装统计代码、脚本被拦截或机器人访问可能影响计数。" +
      (rows.find((row) => row.scopeNote)?.scopeNote ??
        (rows[0].scope.includes("高校")
          ? "学生运营的独立网站，不能代表学校官网。"
          : ""))
    );
  if (rows[0].monthlyPv)
    return "企业在发行文件中披露的历史自然月 PV，域名运营方可能已变更。不能代表当前流量。";
  if (rows[0].period === "未注明统计期")
    return rows.length > 1
      ? "两份材料未注明统计期，数字不一致。保留两种说法，不合并或取平均。"
      : "网站自述未注明统计期，不能据此判断近期流量。";
  if (rows[0].kind === "学校年报")
    return "仅覆盖所列主页或栏目。人次、累计值和页面浏览量分开记录，单日样本不另加到当月。";
  return "历史披露，UV 表示独立访客，PV 表示页面浏览量。不可用作当前流量。";
};
export function disclosureReport(url) {
  if (
    url.pathname === "/" &&
    !url.username &&
    !url.password &&
    !url.port &&
    !url.search &&
    ["http:", "https:"].includes(url.protocol) &&
    Object.hasOwn(portals, url.hostname)
  ) {
    const entry = portals[url.hostname];
    const [month, pv] = Object.entries(entry.months)
      .sort(([a], [b]) => a.localeCompare(b))
      .at(-1);
    return {
      status: "ready",
      metric: "disclosure",
      source: entry.provider,
      sourceKind: "public-analytics",
      measuredHost: url.hostname,
      url: url.origin + "/",
      sourceUrl: entry.catalog,
      facts: [
        {
          label: "门户月度 PV",
          value: pv.toLocaleString("en-US"),
          unit: month,
        },
      ],
      note: entry.attribution,
      points: [],
    };
  }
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
