import { showSiteCheck } from "./cn-sites-view.js";
import { communityReport, forumAddresses } from "./cn-sites.js";
import { setupTransfer } from "./transfer-view.js";
import {
  setupDisclosures,
  showDisclosures,
  setupDepth,
} from "./disclosure-view.js";
import { disclosureReport, evidenceHosts } from "./disclosures.js";
import { showReach, setupReach } from "./reach-view.js";
import { domainReach, sparseHosts } from "./reach.js";
import lookup from "./data/reach-index.json" with { type: "json" };
import { auditedMonth, publication } from "./sector-report.js";
import { setupHorizons, renderOutlook } from "./horizon-view.js";
import { setupPrecision } from "./precision-view.js";
import { wikiMonth } from "./wiki-month.js";
import wiki from "./data/wiki-month.json" with { type: "json" };
import { dailyCounter, counterHosts } from "./counter-report.js";
import { profileFor, snapshot } from "./domestic.js";
import { renderProfile, setupDomesticStudy } from "./domestic-view.js";
import { annualIndex, annualReport } from "./cn-reports.js";
import { campuses, campusReport, campusBranches } from "./campus.js";

const id = (name) => document.getElementById(name);
function query(input) {
  id("site").value = input;
  const target = id("disclosure");
  id("hz-report").hidden = true;
  id("hz-report").open = false;
  target.replaceChildren();
  id("result").hidden = false;
  id("error").hidden = true;
  let url;
  try {
    url = new URL(input.includes("://") ? input : "https://" + input);
    if (
      !["http:", "https:"].includes(url.protocol) ||
      !url.hostname.includes(".") ||
      url.username ||
      url.password ||
      url.port
    )
      throw Error();
  } catch {
    id("result").hidden = true;
    id("error").hidden = false;
    return;
  }
  const annual = campusReport(url) ?? annualReport(url);
  const counter = dailyCounter(url);
  const community = communityReport(url);
  const evidence = disclosureReport(url);
  showDisclosures(document, url, query);
  const profile = profileFor(url, annual);
  renderProfile(document, profile);
  id("domain").textContent = url.hostname;
  const line = (name, tag = "p") => {
    const el = document.createElement(tag);
    el.textContent = name;
    target.append(el);
    return el;
  };
  const archive = wikiMonth(url);
  const audited = auditedMonth(url, Date.now());
  const reach = domainReach(url);
  showSiteCheck(document, url, community);
  showReach(
    document,
    reach,
    community ||
      evidence ||
      annual ||
      counter ||
      archive ||
      audited ||
      profile?.forecast ||
      publication(url),
  );
  const sourceLink = (text, href) => {
    const link = line(text, "a");
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.href = href;
  };
  if (archive) {
    line(archive.source + " · " + archive.periodStart + " 至 " + archive.asOf);
    line(archive.facts[0].value.toLocaleString("zh-CN") + " PV", "strong");
    sourceLink("查看 Wikimedia 数据", archive.sourceUrl);
    renderOutlook(id("hz-report"), archive);
  } else if (audited) {
    line("ACPM · 2026 年 11 月 · 认证浏览量");
    line(publication(url).pv.toLocaleString("zh-CN") + " PV", "strong");
    sourceLink("核对月报", audited.sourceUrl);
  } else if (annual) {
    if (annual.metric === "annual-pv") {
      const [year, pv, uv] = annual.years[0];
      line(year + " 年 · 官方年报 · 全站浏览量");
      line(pv.toLocaleString("zh-CN") + " PV", "strong");
      line(
        "独立用户访问总量 " + uv.toLocaleString("zh-CN") + " 个，按日去重。",
      );
    } else {
      line(annual.facts[0].label);
      line(annual.facts[0].value, "strong");
      line(annual.facts[1].value + "。沿用校方的统计口径。");
    }
    sourceLink("查看年报原文", annual.sourceUrl);
  } else if (counter) {
    line(counter.note);
    for (const r of counter.facts)
      line(r.label + "　" + r.value.toLocaleString("zh-CN") + " PV");
    const link = line("查看 TOPlist 计数器", "a");
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.href = counter.sourceUrl;
  } else if (community) {
    line(community.source);
    for (const f of community.facts)
      line(
        f.label + "　" + f.value.toLocaleString("zh-CN") + " " + f.unit,
        "strong",
      );
    line(community.note);
    sourceLink("核对社区统计", community.sourceUrl);
    sourceLink(
      "查看当前公开主题",
      new URL("latest.json?order=created&page=0", community.sourceUrl).href,
    );
  } else if (evidence) {
    line(evidence.source);
    for (const fact of evidence.facts) {
      line(fact.unit + " · " + fact.label);
      line(fact.value, "strong");
    }
  } else if (!profile?.forecast) {
    if (!profile && !reach) line("目录暂未收录此域名。");
    line("离线快照内没有这个网站的全站实测 PV。");
  }
  if (url.pathname === "/") {
    for (const row of campuses.filter(
      (r) =>
        r.joint &&
        r.host.replace(/^www\./, "") === url.hostname.replace(/^www\./, ""),
    )) {
      line(
        row.name +
          " · " +
          row.period +
          " · " +
          row.scope +
          "，" +
          row.metric +
          row.value +
          "，无法单独归给主站。",
      );
      sourceLink(
        "核对合计口径",
        row.url + (row.page ? "#page=" + row.page : ""),
      );
    }
    for (const [host, name] of campusBranches(url.hostname)) {
      const link = line(name + " ›", "button");
      link.type = "button";
      link.addEventListener("click", () => query(host));
    }
  }
  target.hidden = !target.childElementCount;
  const check = profile?.forecast?.check;
  if (check && check !== "fixed") {
    id("domestic-scope").value = check;
    id("domestic-scope").dispatchEvent(new Event("change"));
  }
}
setupDomesticStudy(document);
setupHorizons(document);
setupReach(document);
setupDepth(document);
setupTransfer(document);
setupDisclosures(document, query);
setupPrecision(document);
const hosts = Object.keys(snapshot.catalog);
id("stamp").textContent =
  "公开信号覆盖 " +
  (Object.keys(lookup.rows).length + sparseHosts.length).toLocaleString(
    "zh-CN",
  ) +
  " 个域名或主机";
const matches = [
  ...new Set(
    [
      ...hosts,
      ...Object.keys(lookup.rows),
      ...counterHosts,

      ...Object.keys(wiki.rows),
      ...Object.keys(snapshot.forecasts),
      ...annualIndex().map((r) => r.host),
      ...campuses.map((r) => r.host),
    ]
      .map((host) => host.replace(/^www\./, ""))
      .concat(forumAddresses, evidenceHosts, sparseHosts),
  ),
].sort();
id("site").addEventListener("input", () => {
  const term = id("site")
    .value.toLowerCase()
    .replace(/^www[.]/, "");
  id("match").replaceChildren(
    ...matches
      .filter((h) => h.replace(/^www\./, "").startsWith(term))
      .slice(0, 12)
      .map((h) => new Option(h, h)),
  );
});
id("lookup").addEventListener("submit", (e) => {
  e.preventDefault();
  query(id("site").value.trim());
});
for (const b of document.querySelectorAll("[data-host]"))
  b.addEventListener("click", () => query(b.dataset.host));
query("www.suzhou.gov.cn");

id("try-next").addEventListener("click", () => {
  id("pr-calculator").open = true;
});
