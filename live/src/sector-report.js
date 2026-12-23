import { ui, locale } from "./locale.js";
import data from "./data/sectors.json" with { type: "json" };

const index = new Map();
for (const item of data.published) {
  for (const domain of new Set(item.domains)) {
    index.set(domain, index.has(domain) ? null : item);
  }
}
const base = "https://www.acpm.fr";
export function publication(url) {
  if (url.pathname !== "/") return null;
  return index.get(url.hostname.replace(/^www\./, "")) ?? null;
}

export function auditedMonth(url, now) {
  const r = publication(url);
  if (
    !r ||
    r.domains.length !== 1 ||
    !Number.isFinite(now) ||
    now < Date.parse("2026-12-17T00:00:00Z")
  )
    return null;
  return {
    url: url.origin + "/",
    measuredHost: r.domains[0],
    status: "ready",
    metric: "audited-month",
    source: "ACPM · 月度认证",
    sourceKind: "public-analytics",
    sourceUrl: base + r.path,
    asOf: data.end,
    periodStart: data.start,
    facts: [
      { label: "2026 年 11 月浏览量", value: r.pv, unit: "PV" },
      { label: "访问次数", value: r.visits, unit: "次" },
      {
        label: "平均浏览深度",
        value: Number((r.pv / r.visits).toFixed(2)),
        unit: "页 / 次",
      },
      { label: "统计范围", value: r.domains[0], unit: "" },
    ],
    points: [],
    note: "ACPM 认证的单域名网站月度合计。固定快照，不含应用流量。来源页按月更新，可核对 2026 年 11 月。",
  };
}

export function relatedPublisher(url, doc) {
  const r = publication(url);
  const node = doc.getElementById("sector-related");
  node.hidden = !r || r.domains.length < 2;
  node.replaceChildren();
  if (node.hidden) return;
  const text = doc.createElement("p");
  text.textContent =
    r.name +
    " · " +
    r.domains.length +
    ui(" 个域名合计 ") +
    r.pv.toLocaleString(locale) +
    ui(" PV。ACPM 2026 年 11 月统计，无法从合计值拆出当前域名的浏览量。");
  const a = doc.createElement("a");
  a.href = base + r.path;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  a.textContent = ui("核对品牌统计范围 ›");
  node.append(text, a);
}

export function convertPublisher(visits, key) {
  const rule = data.converters[key];
  if (
    !Object.hasOwn(data.converters, key) ||
    !Number.isSafeInteger(visits) ||
    visits < rule.min ||
    visits > rule.max
  )
    return null;
  const x = Math.log(visits);
  let log = rule.center;
  if (rule.method === "trend") log = rule.bias + rule.slope * (x - rule.mean);
  else if (rule.method === "bands")
    log = rule.values[rule.edges.filter((e) => x >= e).length];
  else if (rule.method !== "median") return null;
  const d = Math.max(0, log);
  return {
    estimate: Math.round(Math.exp(x + d)),
    lower: Math.max(visits, Math.floor(Math.exp(x + d - rule.radius))),
    upper: Math.ceil(Math.exp(x + d + rule.radius)),
    depth: Math.exp(d),
  };
}
