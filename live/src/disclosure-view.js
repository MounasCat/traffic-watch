import { reportLink as lookupLink } from "./dashboard-links.js";
import { reportTerm, reportedValue } from "./report-copy.js";
import { english, ui, locale } from "./locale.js";
import { add, choices, link } from "./study-controls.js";
import {
  branchesFor,
  caution,
  disclosures,
  evidenceFor,
  evidenceHosts,
} from "./disclosures.js";
import study from "./data/disclosure-cases.json" with { type: "json" };
import { setDigits } from "./showcase/digits.js";

function jump(parent, h, text, query) {
  const item = add(parent, query ? "button" : "a", text + " ›");
  if (query) {
    item.type = "button";
    item.addEventListener("click", () => {
      query(h);
      parent.ownerDocument
        .getElementById("result")
        .scrollIntoView({ block: "start" });
    });
  } else item.href = lookupLink(h);
}
function scopeNote(rows) {
  if (!english) return caution(rows);
  const [first] = rows;
  if (first.hosts) {
    const scope = rows.find((row) => row.scopeNote)?.scopeNote;
    const detail = scope
      ? reportTerm(scope)
      : first.scope.includes("高校")
        ? "This student-run site is independent of the university website."
        : "";
    return (
      "Full calendar month in Beijing time. Public counters cover " +
      first.hosts.join(", ") +
      ". Tracking gaps, blockers and bots can affect totals. " +
      detail
    );
  }
  if (first.monthlyPv)
    return "Historical monthly PV from a company filing. Domain ownership may have changed.";
  if (first.period === "未注明统计期")
    return rows.length > 1
      ? "These sources disagree and give no reporting period. Both figures are preserved separately."
      : "The publisher gave no reporting period. Current traffic is unknown.";
  if (first.kind === "学校年报")
    return "Covers only the named homepage or section. Keep person-visits, cumulative figures and pageviews separate. Daily examples are already included in the monthly totals.";
  return "Historical figures only. UV counts unique visitors and PV counts pageviews.";
}

function series(parent, rows) {
  const list = add(parent, "div", null, "claim-list");
  for (const row of rows) {
    const item = add(list, "details");
    const summary = add(item, "summary");
    add(summary, "span", reportTerm(row.period));
    add(
      summary,
      "span",
      reportTerm(row.scope) + " · " + reportTerm(row.metric),
    );
    add(summary, "strong", reportedValue(row.value));
    if (row.filingDate)
      add(
        item,
        "p",
        row.filingForm +
          " · " +
          row.filingDate +
          ui(" · 第 ") +
          row.filingPage +
          ui(" 页"),
      );
    const quote = add(item, row.hosts ? "p" : "blockquote", row.quote);
    if (english && /\p{Script=Han}/u.test(row.quote)) quote.lang = "zh-CN";
    link(item, row);
  }
}
export function showDisclosures(doc, url, query) {
  const root = doc.getElementById("site-evidence");
  const rows = evidenceFor(url),
    branches = branchesFor(url);
  root.replaceChildren();
  root.hidden = !rows.length && !branches.length;
  if (rows.length) {
    add(root, "h3", reportTerm(rows[0].name) + ui(" · 披露原文"));
    add(root, "p", scopeNote(rows) + ui(" 展开各项查看引文和出处。"));
    series(root, rows);
  }
  if (branches.length) {
    add(root, "h3", reportTerm(branches[0].name) + ui(" · 分站数据"));
    add(root, "p", ui("以下网站各自统计，不能合并为主站流量。"));
    const links = add(root, "div", null, "claim-links");
    for (const row of branches)
      jump(links, row.host, reportTerm(row.scope.split(" · ")[0]), query);
  }
}
export function setupDisclosures(doc, query) {
  const root = doc.getElementById("evidence-library");
  const head = add(root, "div", null, "reach-head");
  add(head, "h2", ui("国内网站公开披露"));
  const hosts = evidenceHosts.map((h) => {
    const r = disclosures.find((x) => x.host === h);
    return [h, reportTerm(r.name) + " · " + h];
  });
  const select = choices(head, ui("选择披露网站"), hosts);
  const content = add(root, "div", null, "claim-body");
  function update() {
    const h = select.value || hosts[0][0];
    const rows = evidenceFor(new URL("https://" + h));
    content.replaceChildren();
    const nav = add(content, "div", null, "reach-head");
    add(
      nav,
      "span",
      evidenceHosts.length +
        ui(" 个域名 · ") +
        disclosures.length +
        ui(" 条记录"),
    );
    jump(nav, h, ui("查询该网站"), query);
    add(content, "p", scopeNote(rows) + ui(" 展开可核对原文。"));
    series(content, rows);
  }
  select.addEventListener("change", update);
  update();
}
const times = (x) => x.toFixed(3) + ui(" 倍");
const pages = (n) =>
  english
    ? n.toLocaleString(locale, {
        notation: "compact",
        maximumSignificantDigits: 4,
      })
    : (n / 10000).toLocaleString(locale, { maximumFractionDigits: 1 }) +
      ui(" 万");
export function setupDepth(doc) {
  const root = doc.getElementById("depth-study");
  const head = add(root, "div", null, "reach-head");
  add(head, "h2", ui("用访客数估算浏览量"));
  const { cases, summary } = study;
  const select = choices(
    head,
    ui("选择历史验证期"),
    cases.map((r, i) => [
      String(i),
      (r.host === "v.ifeng.com" ? ui("凤凰视频") : ui("汽车之家")) +
        " · " +
        reportTerm(r.now.period),
    ]),
  );
  add(
    root,
    "p",
    ui(
      "把上年同期每位访客的浏览页数乘以本期日均独立访客数（UV），再与直接沿用上年同期日均 PV 比较。两站共 ",
    ) +
      cases.length +
      ui(" 组历史样本，全部采用艾瑞监测口径。"),
  );
  const stats = add(root, "div", null, "reach-stats");
  const values = [
    ui("本期日均 UV"),
    ui("换算日均 PV"),
    ui("披露日均 PV"),
    ui("换算误差"),
  ].map((title) => {
    const slot = add(stats, "div");
    add(slot, "span", title);
    return add(slot, "strong");
  });
  const compare = add(root, "p");
  compare.setAttribute("aria-live", "polite");
  const links = add(root, "div", null, "claim-links");
  function update() {
    const r = cases[Number(select.value || 0)];
    [
      pages(r.now.uv),
      pages(r.estimates.depth),
      pages(r.now.pv),
      times(r.errors.depth),
    ].forEach((v, i) => setDigits(values[i], v));
    compare.textContent =
      ui("上年同期日均 PV 为 ") +
      pages(r.before.pv) +
      ui("，日均 UV 为 ") +
      pages(r.before.uv) +
      ui("，每位访客约浏览 ") +
      (r.before.pv / r.before.uv).toFixed(2) +
      ui(" 页。直接沿用上年 PV 的误差为 ") +
      times(r.errors.previous) +
      ui("。");
    links.replaceChildren();
    link(links, { kind: ui("上年文件"), url: r.before.url });
    link(links, { kind: ui("本期文件"), url: r.now.url });
  }
  add(
    root,
    "p",
    ui("换算在 ") +
      summary.depth.wins +
      ui(" 组中误差较小。直接沿用和换算的中位误差分别为 ") +
      times(summary.previous.median) +
      ui(" 和 ") +
      times(summary.depth.median) +
      ui("，最大误差从 ") +
      times(summary.previous.worst) +
      ui(" 降至 ") +
      times(summary.depth.worst) +
      ui("。这是历史案例，不能说明其他网站也有效。"),
  );
  select.addEventListener("change", update);
  update();
}
