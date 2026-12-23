import { publisherName, reportTerm } from "./report-copy.js";
import { english, ui, locale } from "./locale.js";
import study from "./data/cn-sites.json" with { type: "json" };
const choices = {
  paired: [
    ui("双窗口 · 主题浏览"),
    ui("沿用较早主题均值"),
    ui("按曝光时间校正"),
  ],
  views: [ui("中文社区 · 主题浏览"), ui("按主题数"), ui("按主题和跟帖数")],
  business: [ui("企业产品社区"), ui("按主题数"), ui("按主题和跟帖数")],
  community: [ui("普通兴趣与技术社区"), ui("按主题数"), ui("按主题和跟帖数")],
  prior: [ui("前一窗口 · 主题浏览"), ui("按主题数"), ui("按主题和跟帖数")],
  active: [ui("中文社区 · 活跃账号"), ui("按主题数"), ui("按发帖和注册数")],
  campus: [ui("高校 · 逐学年验证"), ui("沿用上一学年"), ui("平滑大幅波动")],
  december: [
    ui("凤凰网 · 历史日均 PV"),
    ui("沿用上年同期"),
    ui("减半对数增速"),
  ],
};
const factor = (x) => x.toFixed(3) + ui(" 倍");
const num = (n) => Math.round(n).toLocaleString(locale);
function countUnit(row, active = false) {
  if (active && !row.unit) return ui(" 个账号");
  if (!english) return row.unit ?? " 次";
  return " " + (row.unit ? reportTerm(row.unit) : "views");
}
export function setupSiteStudy(doc) {
  const root = doc.getElementById("cn-sites-study");
  if (!root) return;
  root.innerHTML = `
 <div class="reach-head"><h2>${ui("国内网站与中文社区回测")}</h2>
 <select aria-label="${ui("选择国内回测组")}" id="cn-sites-group"></select></div>
 <p class="cn-site-context"></p>
 <div class="reach-stats"><div><span></span><strong></strong></div><div><span></span><strong></strong></div>
 <div><span>${ui("误差在两倍内")}</span><strong></strong></div><div><span>${ui("误差降低")}</span><strong></strong></div></div>
 <p class="cn-site-compare" aria-live="polite"></p>
 <div class="reach-head"><h3>${ui("逐条核对")}</h3><select aria-label="${ui("选择验证样本")}" id="cn-sites-case"></select></div>
 <div class="reach-history" aria-live="polite"><span></span><strong></strong><p></p><div class="claim-links"></div></div>
 <p>${ui("前两项为中位误差倍数，越接近 1 越好。各组统计期和指标不同。小样本结果无法说明任意网址的全站流量精度。")}</p>`;
  const group = root.querySelector("#cn-sites-group"),
    example = root.querySelector("#cn-sites-case");
  function option(parent, label, key) {
    const o = doc.createElement("option");
    o.value = key;
    o.textContent = label;
    parent.append(o);
  }
  for (const [key, [name]] of Object.entries(choices)) option(group, name, key);
  function current() {
    const key = group.value || "paired";
    return {
      key,
      rows:
        study.trials[key] ?? study.trials.views.filter((r) => r.group === key),
    };
  }
  function show() {
    const { key, rows } = current();
    const row = rows[Number(example.value || 0)];
    const box = root.querySelector(".reach-history");
    const unit = countUnit(row, key === "active");
    const site = study.sites.find((r) => r.host === row.host);
    box.querySelector("span").textContent = [
      publisherName(row.name),
      row.host,
      reportTerm(row.period),
      reportTerm(row.metric),
    ]
      .filter(Boolean)
      .join(" · ");
    box.querySelector("strong").textContent =
      ui("公开值 ") +
      num(row.actual) +
      unit +
      ui("，估算 ") +
      num(row.estimate) +
      unit;
    const inputs =
      key === "paired"
        ? ui`较早的 ${num(row.oldCount)} 个主题累计 ${num(row.oldViews)} 次浏览。较新组有 ${num(row.visible)} 个主题，其他站给出的校正系数为 ${row.factor.toFixed(3)}`
        : site
          ? key === "active"
            ? num(site.posts) +
              ui(" 篇帖子、") +
              num(site.users) +
              ui(" 个新账号")
            : num(row.visible) +
              ui(" 个主题、") +
              num(row.followups) +
              ui(" 条跟帖")
          : ui("前两期分别为 ") +
            num(row.previous) +
            unit +
            ui("、") +
            num(row.baseline) +
            unit;
    box.querySelector("p").textContent =
      inputs +
      ui("。基准估算 ") +
      num(row.baseline) +
      unit +
      ui("，新方法误差 ") +
      factor(Math.max(row.actual / row.estimate, row.estimate / row.actual)) +
      ui("。");
    const links = box.querySelector("div");
    links.replaceChildren();
    function addLink(url, label) {
      const a = doc.createElement("a");
      a.href = url;
      a.rel = "noopener noreferrer";
      a.target = "_blank";
      a.textContent = label;
      links.append(a);
    }
    addLink(
      row.url,
      site && key !== "active"
        ? ui("当前主题列表（会更新） ›")
        : ui("查看来源 ›"),
    );
    if (site) addLink(site.base, ui("社区首页 ›"));
  }
  function update() {
    const { key, rows } = current();
    const stats = study.checks[key];
    const context = {
      paired: ui(
        "2026 年 10 月 22 日至 11 月 20 日和随后 30 天各取一批公开主题。同在 12 月 22 日读取累计浏览数，用本站较早一批的篇均浏览和其他站两批的变化比，估算本站较新一批的累计浏览。属于同期回测，不代表全站月度 PV。",
      ),
      active: ui(
        "用帖子量、新注册账号估算社区近 30 天活跃账号。按站留出，未统计匿名访客。",
      ),
      campus: ui(
        "同校、同站点范围、同指标连续三个学年。仅以前两年估第三年，同一学校可多次出现，按年报保留人次或次数。",
      ),
      december: ui(
        "仅用凤凰网同一渠道前两年 12 月日均 PV 估算第三年。来自历史 SEC 文件，不能外推当前流量。",
      ),
    };
    const period =
      key === "prior"
        ? ui("10 月 22 日至 11 月 20 日")
        : ui("11 月 21 日至 12 月 20 日");
    root.querySelector(".cn-site-context").textContent =
      context[key] ??
      ui("2026 年 ") +
        period +
        ui(
          "发布的公开主题，截至 12 月 22 日采集时的累计浏览次数。每次留出整个站点，使用其他站点拟合。只统计样本主题，不代表全站月度 PV。",
        );
    const labels = root.querySelectorAll(".reach-stats span");
    labels[0].textContent = choices[key][1];
    labels[1].textContent = choices[key][2];
    const values = [
      factor(stats.baseline.median),
      factor(stats.current.median),
      (100 * stats.current.within2).toFixed(1) + "%",
      stats.wins + " / " + stats.count,
    ];
    root.querySelectorAll(".reach-stats strong").forEach((el, i) => {
      el.textContent = values[i];
    });
    const ci = stats.ratio95;
    root.querySelector(".cn-site-compare").textContent =
      ui("第 90 百分位误差从 ") +
      factor(stats.baseline.p90) +
      ui(" 变为 ") +
      factor(stats.current.p90) +
      ui("。") +
      (ci
        ? ui("中位误差比的 95% 重采样区间为 ") +
          ci.join(" – ") +
          ui("。") +
          (ci[0] <= 1 && ci[1] >= 1 ? ui("区间包含 1，改善尚不确定。") : "")
        : "");
    if (key === "prior")
      root.querySelector(".cn-site-compare").textContent += ui(
        "有 4 站未取全较早窗口，已排除。对其余站点，新方法的中位误差和尾部误差都更高。",
      );
    example.replaceChildren();
    rows.forEach((r, i) =>
      option(
        example,
        publisherName(r.name) + (r.period ? " · " + reportTerm(r.period) : ""),
        String(i),
      ),
    );
    show();
  }
  group.addEventListener("change", update);
  example.addEventListener("change", show);
  update();
}

// Pair the disclosure with the matching historical case only. Older, unassigned
// university scopes can be studied separately but never inherit a root URL.
export function showSiteCheck(doc, url, community) {
  const root = doc.getElementById("cn-site-check");
  if (!root) return;
  root.replaceChildren();
  root.hidden = true;
  if (url.search || url.port || url.username || url.password || url.hash)
    return;
  let result, context;
  if (community) {
    const matches = (r) => r.host === community.measuredHost;
    const pair = study.trials.paired.find(matches);
    result = pair ?? study.trials.views.find(matches);
    context = pair
      ? ui("使用本站前一批主题的篇均浏览，再用其他站点校正发布时间差异。")
      : ui("只使用本站公开主题数和跟帖数，留出本站全部浏览计数。");
  } else if (url.pathname === "/") {
    const host = url.hostname.replace(/^www\./, "");
    result = [...study.trials.campus, ...study.trials.december]
      .filter(
        (r) =>
          r.host &&
          (r.host === url.hostname ||
            r.host === "www." + host ||
            (r.host === host && host === "ifeng.com")),
      )
      .sort((a, b) => b.year - a.year)[0];
    context = ui("用同一站点、同一指标的前两期数据回测。");
  }
  if (!result) return;
  const unit = countUnit(result);
  const box = doc.createElement("div");
  box.className = "reach-history";
  const label = doc.createElement("span");
  label.textContent =
    ui("历史回测 · ") +
    (community
      ? ui("公开新主题累计浏览")
      : reportTerm(result.period) + " · " + reportTerm(result.metric));
  const line = doc.createElement("strong");
  line.textContent =
    ui("估算 ") +
    num(result.estimate) +
    unit +
    ui("，公开值 ") +
    num(result.actual) +
    unit;
  const text = doc.createElement("p");
  text.textContent =
    context +
    ui("估算误差 ") +
    factor(
      Math.max(
        result.estimate / result.actual,
        result.actual / result.estimate,
      ),
    ) +
    ui("。该结果只适用于本次样本。");
  const a = doc.createElement("a");
  a.textContent = community
    ? ui("当前主题列表（会更新） ›")
    : ui("核对历史披露 ›");
  a.href = result.url;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  box.append(label, line, text, a);
  root.append(box);
  root.hidden = false;
}
