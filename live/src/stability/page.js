import { defaultHost, findSite, limit, months, sites } from "./model.js";
import { breakdown, detail, pv, words } from "./view.js";

const repo = "https://github.com/MounasCat/traffic-watch";
const study =
  repo +
  "/blob/9ac080b943b0accbaa43b4d7e615efbef6f84c04/docs/v40-validation.md";

export function modeNote(en, mode) {
  const t = words(en);
  if (mode === "best")
    return t(
      "Uses the answers. This is the smallest value with the most hits, never a forecast.",
      "已看过答案。这里选的是能命中最多月份的最小整数，不能当作预测成绩。",
    );
  if (mode === "custom")
    return t(
      "Your own scenario. Your number stays in this browser and is left out of the public link.",
      "这是你的试算。数值只留在本机，复制的公开案例链接不含这个数。",
    );
  if (mode === "activity")
    return t(
      "The activity formula was chosen after reviewing these sites. It is experimental.",
      "查看这批站点的结果后才选出的活跃度公式，仅作实验对照。",
    );
  return t(
    "The primary model uses page structure. It has no historical traffic from this site.",
    "主模型只用网站结构，不读取这个站任何月份的历史流量。",
  );
}

export function stabilityPage(en) {
  const t = words(en);
  const site = findSite(defaultHost);
  const base = en ? "/en" : "";
  const other = t("zh-CN", "en");
  const home = t("/en", "/?lang=zh");
  const report = breakdown(en, site, site.primary);
  const last = months.length - 1;
  const arrow = `<svg class="out" aria-hidden="true" width="13" height="13" viewBox="0 0 16 16"><path d="M3 13 13 3M4 3H13V12" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"/></svg>`;
  const heading = t(
    "How long does a traffic estimate last?",
    "一份流量估值，能用几个月？",
  );
  return `<!doctype html>
<html lang="${t("en", "zh-CN")}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<!-- metadata -->
<link rel="stylesheet" href="/style.css">
<link rel="stylesheet" href="/stability.css">
<script src="/theme.js"></script>
<script src="/language.js" defer></script>
<script src="/stability.js" defer></script>
</head>
<body>
<header>
  <div class="wrap top">
    <a class="brand" href="${home}"><img src="/brand.svg" alt="" width="30" height="30">${t("Traffic Watch", "流量观察")}</a>
    <nav>
      <a href="${base}/blind">${t("Check your site", "核对自己的网站")}</a>
      <a id="other" href="${t("/stability", "/en/stability")}" data-language="${other}" hreflang="${other}" lang="${other}">${t("中文", "English")}</a>
      <a class="git" href="${repo}">GitHub${arrow}</a>
    </nav>
  </div>
</header>
<main class="wrap">
  <div class="lead">
    <div class="kicker">${t("MONTHLY PAGEVIEWS", "全站月度 PV")} <i></i> 2025.11 – 2026.11</div>
    <h1>${heading}</h1>
    <p>${t("Try one estimate across 13 months. For 13 of these 38 sites, no fixed daily rate can keep every month below 1.8× error.", "拖动估值，试试 38 个站的真实月报。其中 13 个站无论选哪个固定日均值，都有月份误差达到或超过 1.8 倍。")}</p>
  </div>
  <noscript>${t("The initial chart and table show the primary estimate. Enable JavaScript to change the site or estimate.", "静态图表和月表显示首站的主估值。启用 JavaScript 后可切换网站和调节估值。")}</noscript>
  <section class="panel" aria-label="${t("Explore published monthly reports", "逐月检验估值")}">
    <div class="controls">
      <label for="sample">${t("Website", "选择网站")} <span>${sites.length} ${t("sites", "个站")}</span></label>
      <select id="sample">${sites.map((s) => `<option value="${s.host}"${s === site ? " selected" : ""}>${s.host}</option>`).join("")}</select>
      <p id="kind" class="note">${report.kind}</p>
      <div class="line"></div>
      <label for="point">${t("30-day estimate", "30 天估值")} <span>PV</span></label>
      <input type="number" inputmode="numeric" min="1" max="${limit(site)}" id="point" step="1" value="${site.primary}" aria-describedby="explain notice" autocomplete="off">
      <input type="range" step="1" id="slider" min="1" max="${limit(site)}" value="${site.primary}" aria-label="${t("Adjust 30-day estimate", "调节 30 天估值")}">
      <div id="notice" role="alert"></div>
      <div id="choices" role="group" aria-label="${t("Estimate presets", "估值方案")}">
        <button type="button" data-mode="primary" aria-pressed="true">${t("V37 primary", "V37 主值")}</button>
        <button type="button" data-mode="activity" aria-pressed="false">${t("V40 test", "V40 实验")}</button>
        <button type="button" data-mode="best" aria-pressed="false">${t("Best fit in hindsight", "事后最多能中几个月？")}</button>
      </div>
      <p class="note" id="explain">${modeNote(en, "primary")}</p>
    </div>
    <div class="visual">
      <div class="scoreRow">
        <div>
          <p class="mini">${t("ERROR BELOW 1.8×", "误差严格低于 1.8 倍")}</p>
          <h2><span id="hits">${report.hits}</span> <span class="total">/ <span id="total">${report.count}</span> ${t("months", "个月")}</span></h2>
          <div id="announcement" class="visually-hidden" role="status">${report.summary}</div>
        </div>
        <ul class="legend">
          <li class="good">${t("Hit", "达标")}</li>
          <li class="miss">${t("Miss", "未达标")}</li>
          <li class="guide">${t("Estimate", "估值")}</li>
          <li class="absent">${t("Missing", "缺测")}</li>
        </ul>
      </div>
      <div class="plot" aria-label="${t("Reported PV by month", "逐月实测 PV")}" role="group">
        <div class="axis" aria-hidden="true" id="ticks">${report.graphic.axis}</div>
        <div class="bars">
          <svg id="plot" aria-hidden="true" viewBox="0 0 650 240" preserveAspectRatio="none">${report.graphic.shapes}</svg>
          <div id="monthButtons">
           ${months.map((m, i) => `<button type="button" aria-label="${report.graphic.labels[i]}" aria-pressed="${i === last}" data-month="${i}"><span>${m.slice(5)}</span></button>`).join("")}
          </div>
        </div>
      </div>
      <div class="period"><span>2025</span><span>2026</span><span>${t("Select a month to inspect", "点选月份查看实测")}</span></div>
      <div id="focus" aria-live="polite">${detail(en, report.rows[last], last)}</div>
    </div>
  </section>
  <div class="actions">
    <div>
      <button id="copy" class="primary" type="button">${t("Copy public example", "复制公开案例链接")}</button>
      <button id="download" type="button">${t("Save CSV", "下载月表 CSV")}</button>
    </div>
    <a id="source" href="${base}/lookup/${site.host}">${t("View site sources", "核对站点来源")}${arrow}</a>
  </div>
  <p id="copied" role="status"></p>
  <details>
    <summary>${t("See all 13 months", "查看 13 个月的数字")}</summary>
    <table>
      <caption id="caption">${site.host} · ${t("30-day base", "30 天估值")} ${pv(site.primary)} PV</caption>
      <thead><tr>${(en ? ["Month", "Reported", "Estimate", "Error", "Result"] : ["月份", "实测 PV", "估计 PV", "误差", "判定"]).map((c) => `<th scope="col">${c}</th>`).join("")}</tr></thead>
      <tbody id="measurements">${report.body}</tbody>
    </table>
  </details>
  <article>
    <h2>${t("Why can’t one number work?", "为什么很难一猜就准？")}</h2>
    <p>${t("Take teek.seasir.top. Pageviews rose from 2,021 in October to 6,789 in November 2026. The average per day jumped 3.47×. Adding or subtracting a day doesn’t explain that change.", "以 teek.seasir.top 为例，2026 年 10 月全站记录了 2,021 次浏览，11 月增至 6,789 次。日均流量相差 3.47 倍，只调整当月天数解释不了这次变化。")}</p>
    <p>${t("The dashed line rescales the 30-day estimate to each month’s length. We round to the nearest integer, taking ties to even. Divide the larger of the estimate and report by the smaller. A result of exactly 1.8× counts as a miss.", "虚线按各月天数换算，四舍六入五取偶。估值和实测的较大值除以较小值就是误差倍数。恰好 1.8 倍算未达标。")}</p>
    <p>${t("We checked 238 complete months on 45 public sites. Here you can explore the 231 reports from sites with two or more months. Missing months stay empty. Each report covers one host across tracked pages, in Shanghai time, with a positive count every day. Active sites are overrepresented.", "45 个公开统计站共有 238 份完整月报。这里展示其中有两个月或以上记录的 231 份。缺测不算零。统计范围为单个主机所有已埋点页面，按北京时间逐日核对。要求每天都有正值会偏向活跃站点。")}</p>
    <p>${t("For the 231 observed months the primary estimate hits 115, and the experimental one hits 122. Even if we pick one value for each site after reading its reports, the most we can hit is 204. A site with eleven reports counts eleven times here.", "只看这 231 个有记录的站月，主估值达标 115 个，实验值达标 122 个。即使看完月报后给每站单独挑一个最有利的估值，最多也只能命中 204 个。一个站若有 11 份月报，这里就会算 11 次。")}</p>
    <p>${t("These sites informed model selection. We used a later snapshot to revisit older months. This cannot establish accuracy for new sites without public analytics. An ICP marker is a site’s own statement.", "这批站点的结果参与过选型。我们用较晚的网站快照回看早期月份，无法证明没有公开统计的陌生站也能达到相同精度。备案标记来自网站自述。")}</p>
    <a href="${study + (en ? "" : "#跨月核对")}">${t("Read the study and reproduce it", "查看计算方法和复核代码")}${arrow}</a>
  </article>
  <aside>
    <h2>${t("Do you run a small site?", "你也有一个小站吗？")}</h2>
    <p>${t("Check a November 2026 estimate on your own device. To join a public test, volunteer your site first and keep its pageview count private until we publish a prediction.", "可在本地核对 2026 年 11 月的全站 PV。愿意参加盲测的站主请先只提供公开网址，等预测发布后再核对实测。")}</p>
    <div><a href="${base}/blind">${t("Check your estimate", "核对估值")} →</a>
    <a href="${repo}/issues/23">${t("Volunteer a site", "报名盲测")}${arrow}</a>
    <a class="git" href="${repo}">${t("Star on GitHub", "在 GitHub 上点 Star")}${arrow}</a></div>
  </aside>
  <footer>${t("Public data retains its original terms. Tagged links can count arrivals, comparisons and GitHub clicks by day, channel and language. No selected site or number is included.", "公开数据沿用原条款。带来源的链接可按日、渠道和语言汇总到达、对比和 GitHub 点击。计数不含选择的网站和填写的数字。")}</footer>
</main></body></html>`;
}
