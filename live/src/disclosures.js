// Evidence belongs to a specific homepage and period. Never promote subsite counts.
import portals from "./data/portal-months.json" with { type: "json" };
import publisherSeries from "./data/publisher-series.json" with { type: "json" };
import ownerMonths from "./data/publisher-months.json" with { type: "json" };
import playlist from "./data/playlist-utc.json" with { type: "json" };
import records from "./data/disclosures.json" with { type: "json" };
import external from "./data/cn-external.json" with { type: "json" };
import extra from "./data/cn-extra-months.json" with { type: "json" };
import history from "./data/cn-history.json" with { type: "json" };
import months from "./data/cn-months.json" with { type: "json" };
import transfer from "./data/cn-transfer.json" with { type: "json" };
import followup from "./data/cn-followup.json" with { type: "json" };
import verified from "./data/cn-verified.json" with { type: "json" };

const counters = [
  ...followup.rows,
  ...transfer.rows,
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
// A canonical address locates a publisher's statistics. It cannot turn a
// portal or an application-wide count into an exact-host observation.
export function publicSeries(host) {
  if (Object.hasOwn(publisherSeries, host)) return publisherSeries[host];
  if (host === playlist.canonicalHost)
    return {
      provider: playlist.name,
      scope: "web-application",
      catalog: playlist.source,
      timeZone: playlist.timezone,
      months: playlist.monthlyPageviews,
    };
  if (Object.hasOwn(ownerMonths, host))
    return { ...ownerMonths[host], scope: "publisher-site" };
  if (Object.hasOwn(portals, host))
    return { ...portals[host], scope: "government-portal" };
  return null;
}

// Distinguish property-wide counts even when the same kind of source
// is available for different publishers.
const propertyDetails = {
  Plausible: {
    label: "Plausible 月度 PV",
    note: "Plausible 原生站点计数，UTC+8，未导入其他来源，未按主机筛选。",
  },
  "CUGER · Baidu Tongji": {
    label: "百度统计月度 PV",
    note: "2023 年百度统计月表与逐日计数之和一致。站长未公布时区和主机筛选条件。",
  },
  Fangtuo: {
    label: "方拓工作室月度 PV",
    note: "站方自建计数，UTC+8，逐日合计与月初累计值之差一致。仅覆盖已安装脚本的页面，未按主机筛选。",
  },
};

export function disclosureReport(url) {
  const series = publicSeries(url.hostname);
  if (
    url.pathname === "/" &&
    !url.username &&
    !url.password &&
    !url.port &&
    !url.search &&
    ["http:", "https:"].includes(url.protocol) &&
    series
  ) {
    const entry = series;
    const property = propertyDetails[entry.provider];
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
          label: {
            "web-application": "网页应用月度 PV",
            "publisher-site": "站主披露月度 PV",
            "publisher-host": "按主机统计的 GA4 浏览量",
            "publisher-property": property?.label,
            "counter-project": "Statcounter 项目月度 PV",
            "cloudflare-rum-site": "Cloudflare 浏览器月度 PV（约）",
            "edge-zone": "Cloudflare 区域月度 PV",
            "government-portal": "门户月度 PV",
          }[entry.scope],
          value: pv.toLocaleString("en-US"),
          unit: month,
        },
      ],
      note: {
        "publisher-property": property?.note,
        "counter-project":
          "Statcounter 项目逐日浏览量合计，可能包含多个域名。时区未公布，零值日也可能是统计中断。",
        "publisher-host":
          "发布方按主机汇总 GA4 screenPageViews，未公布统计时区或逐日明细。" +
          (entry.attribution ?? ""),
        "cloudflare-rum-site":
          "站主按 UTC 自然日汇总页面载入，仅覆盖已安装脚本的页面，可能抽样。统计标识可跨主机，未计入地区未知的记录。个人网站不代表高校。",
        "edge-zone":
          "UTC 自然月内整个 Cloudflare 区域的浏览量，可能包括其他主机和机器人。",
        "publisher-site":
          "站主公布的整站月度统计。未注明统计时区，无法逐日核对或确认只覆盖此主机。",
        "web-application":
          "站方按 UTC 记录整个网页应用的载入次数，未按主机筛选。",
        "government-portal": entry.attribution,
      }[entry.scope],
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
