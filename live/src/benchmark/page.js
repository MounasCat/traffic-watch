import { defaults, methods, score, thresholds } from "./score.js";

const words = (en) => (english, chinese) => (en ? english : chinese);
const number = (value) => value.toLocaleString("en-US");
const multiple = (value) => (value === null ? "—" : value.toFixed(2) + "×");
const descriptions = (t, prior, count) => ({
  structure: t(
    "We saved each estimate before reading the site's November count. We used public homepage and sitemap features collected in December, so this is a historical test.",
    "先保存估值，再查看各站 11 月计数。输入来自 12 月采集的首页和站点地图，检验的是历史月份。",
  ),
  revised: t(
    "We used the first seven outcomes to revise the model. Only later sites are scored here. The model uses site structure alone.",
    "用最早 7 站的结果改进模型，按站平衡权重，调整目录规模的算法。这里只检验后续站点，不使用上月计数。",
  ),
  automatic: t(
    "We saved both the discovery decision and the estimate before checking November PV. The URL tool could use October counts or fall back to the revised structure model. Only sites in this later test are included.",
    "先锁定能否找到上月公开计数和最终估值，再核对 11 月。未找到可用计数时，回退到修订的结构模型。只计参加这轮测试的站点。",
  ),
  latest: t(
    `The same URL test with the most recent parser saved before each batch was checked. It found October counts for ${prior} of ${count} sites. The parser changed across batches.`,
    `每批采用查看答案前已保存的最新识别规则。${count} 站中有 ${prior} 站找到了上月计数。各批用到的规则有变化。`,
  ),
  replay: t(
    `We fixed discovery after seeing these results. The CLI could use October counts for ${prior} of ${count} sites. This replay cannot tell us how often an arbitrary URL will have a public counter.`,
    `已看过结果，再修复统计页识别。${count} 站中有 ${prior} 站用到了上月计数。这是复测，无法说明任意网址有多大机会找到公开计数。`,
  ),
});

// Symmetric log scale. Half the actual traffic and twice the actual traffic
// are equally far from the centre. Cap the drawing only, never the number.
export function plot(ratio, limit, hit) {
  const offset = (x) => Math.min(124, Math.max(-124, 31 * Math.log2(x)));
  const x = 130 + offset(ratio),
    half = offset(limit);
  return `<svg class="plot ${hit ? "ok" : "miss"}" viewBox="0 0 260 18" aria-hidden="true" focusable="false">
    <rect x="${130 - half}" y="0" width="${2 * half}" height="18" rx="3" class="target"/>
    <path class="guide" d="M6 9H254 M6 6v6 M68 6v6 M192 6v6 M254 6v6"/>
    <path class="truth" d="M130 0v18"/>
    <path d="M130 9H${x}" stroke="currentColor" stroke-width="3" />
    <circle cx="${x}" cy="9" r="4.3" fill="currentColor"/>
  </svg>`;
}

export function results(en, selection = defaults) {
  const t = words(en);
  const { method, tenths } = selection;
  const { points, count, hits, median, worst, prior } = score(selection);
  const label = tenths / 10;
  const source = {
    "home-structure": t("Structure", "网站结构"),
    "prior-weekday": t("Full October", "完整上月"),
    "partial-weekday": t("Partial October", "上月部分日期"),
  };
  const body = points
    .map((row) => {
      const signal = row.input;
      const direction =
        row.estimate < row.actual
          ? t("Low", "低估")
          : row.estimate > row.actual
            ? t("High", "高估")
            : t("Exact", "相同");
      return `<tr>
      <th scope="row"><a class="host" href="${en ? "/en" : ""}/lookup/${row.host}">${row.host}</a>
        <span>${source[signal]}${row.filing ? " · ICP" : ""}</span></th>
      <td>${number(row.estimate)}</td>
      <td>${number(row.actual)}</td>
      <td class="graphic">${plot(row.estimate / row.actual, label, row.hit)}</td>
      <td class="factor ${row.hit ? "ok" : "miss"}"><strong>${multiple(row.factor)}</strong><span>${direction} · ${row.hit ? t("Hit", "达标") : t("Miss", "未达标")}</span></td>
    </tr>`;
    })
    .join("");
  return `<div class="scores" role="status" aria-live="polite">
      <div><span>${t("Error below", "误差低于")} ${label.toFixed(1)}×</span><strong>${hits}<small> / ${count}</small></strong></div>
      <div><span>${t("Median error", "中位误差")}</span><strong>${multiple(median)}</strong></div>
      <div><span>${t("Largest error", "最大误差")}</span><strong>${multiple(worst)}</strong></div>
    </div>
    <p class="note ${method === "replay" ? "repair" : ""}">${descriptions(t, prior, count)[method]}</p>
    ${
      count
        ? `<table>
      <caption class="visually-hidden">${t("Estimated and recorded monthly pageviews, largest error first", "预估与实测月浏览量，按误差从大到小排列")}</caption>
      <thead><tr>
        <th scope="col">${t("Website", "网站")}</th><th scope="col">${t("Est. PV", "预估 PV")}</th>
        <th scope="col">${t("Actual PV", "实测 PV")}</th>
        <th class="graphic" scope="col"><div class="axis"><span>1/16</span><span>1/4</span><span>1×</span><span>4×</span><span>16×</span></div></th>
        <th scope="col">${t("Error ↓", "误差 ↓")}</th>
      </tr></thead>
      <tbody>${body}</tbody>
    </table>`
        : `<p>${t("No sites in this selection.", "所选范围没有可评分的站点。")}</p>`
    }
    <p class="read-plot">${t("Dots show estimate ÷ actual on a log scale. The middle line is an exact match. Shading shows the selected limit.", "圆点表示预估值除以实测值，按对数刻度排列。中线表示完全相符，阴影表示所选范围。")}</p>`;
}

export function benchmarkPage(en) {
  const t = words(en);
  const home = t("/en", "/?lang=zh");
  const other = t("zh-CN", "en");
  const base = t("/en", "");
  const methodLabels = [
    t("Structure", "结构盲测"),
    t("Revised", "修订模型"),
    t("URL test", "网址盲测"),
    t("By batch", "各批新版"),
    t("After fixes", "修复后复测"),
  ];
  return `<!doctype html>
<html lang="${t("en", "zh-CN")}">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<!-- metadata -->
<script src="/theme.js"></script>
<link rel="stylesheet" href="/style.css"><link rel="stylesheet" href="/benchmark.css">
<script src="/language.js" defer></script><script src="/benchmark.js" defer></script>
</head>
<body>
<header><div class="frame">
 <a class="brand" href="${home}"><img src="/brand.svg" width="29" height="29" alt="">${t("Traffic Watch", "流量观察")}</a>
 <nav><a href="${base}/quiz">${t("Take the quiz", "猜月浏览量")}</a><a id="other-language" data-language="${other}" hreflang="${other}" lang="${other}" href="${t("/benchmark", "/en/benchmark")}">${t("中文", "English")}</a></nav>
</div></header>
<main class="frame">
 <section class="intro">
  <p class="byline">${t("SMALL WEBSITES", "中文小站")} <i></i> ${t("NOVEMBER 2026", "2026 年 11 月")} <i></i> V36</p>
  <h1>${t("How good is a traffic estimate?", "只给网址，月浏览量能估多准？")}</h1>
  <p>${t("Compare estimates with public pageview counts for Chinese-language websites. Pick a method and an error limit, then open any row to check its source.", "用中文小站的公开计数核对每月浏览量。切换方法，调整误差上限，点击域名查看原始记录。")}</p>
 </section>
 <section class="paper" aria-label="${t("Benchmark", "回测结果")}">
  <div class="choices" id="choices" hidden>
   <div id="methods" role="group" aria-label="${t("Estimation method", "估算方法")}">
    ${methods.map((method, i) => `<button type="button" data-method="${method}" aria-pressed="${i === 0}">${methodLabels[i]}</button>`).join("")}
   </div>
   <div class="filters">
    <label><input id="paired" type="checkbox">${t("Same sites for all methods", "仅看五种方法共有的站点")}</label>
    <label><input id="filing" type="checkbox">${t("Visible ICP only", "仅看展示备案号的站点")}</label>
    <label>${t("Limit", "误差上限")} <select id="limit">${thresholds.map((value) => `<option value="${value}"${value === 18 ? " selected" : ""}>${(value / 10).toFixed(1)}×</option>`).join("")}</select></label>
   </div>
  </div>
  <div id="scores">${results(en)}</div>
  <div id="actions" hidden>
   <button type="button" id="download">${t("Download CSV", "下载 CSV")}</button>
   <button type="button" id="share">${t("Copy this view", "复制当前链接")}</button>
   <span id="message" role="status"></span>
  </div>
 </section>
 <section class="explain">
  <h2>${t("Reading the numbers", "怎样读这张表")}</h2>
  <p>${t("One site has one vote. Divide the larger value by the smaller. Estimates of 500 and 2,000 both have a 2× error against a count of 1,000. A result exactly on the limit is a miss. Scores use unrounded values.", "每站只算一次。误差倍数取两数中较大的除以较小的。实测 1,000 次时，估 500 或 2,000 次的误差都是 2 倍。按未四舍五入的结果严格判定，等于上限也算未达标。")}</p>
  <p>${t("Only hosts with an eligible outcome and a recorded prediction for that method appear. Later methods have fewer sites. Public Umami totals must match all daily counts for the same host in Shanghai time. A missing day is never counted as zero.", "每种方法只列有对应预测和合格实测的站点。后加入的方法样本更少。公开 Umami 计数按北京时间覆盖同一主机，月合计必须与每天的计数相符。缺日不补零。")}</p>
  <p>${t("For a direct comparison, select “Same sites for all methods”. The URL test keeps the original discovery rule. The next tab uses the newest rule saved before each batch. The final tab includes fixes made after checking results.", "要在同一组网站上比较，请勾选“仅看五种方法共有的站点”。网址盲测保留最初的识别规则，各批新版使用对应批次揭晓前保存的最后一版，修复后复测包含看过答案后的改动。")}</p>
  <p>${t("Sites with public counters are easier to verify than other small websites. Blocking and missing tracking code can affect the totals. An ICP number is a label on the homepage, not a verified location.", "愿意公开计数的网站更容易进入样本。脚本拦截和漏埋点会影响计数。备案号是首页展示的信息，不能单独证明运营地。")}</p>
  <p>${t("On tagged links we count the first comparison and the first click through to a record, grouped by day, language and channel. We do not send your filters or the selected domain with those counts. GPC and Do Not Track disable these events.", "从推广链接进入时，首次比较和首次打开记录按日期、语言和渠道汇总。计数不附带筛选项或所选域名。开启 GPC 或“请勿跟踪”后跳过这些事件。")}</p>
  <a href="https://github.com/MounasCat/traffic-watch/blob/main/docs/v36.md">${t("Methods, excluded cases and source data ↗", "查看方法、排除记录和原始数据 ↗")}</a>
 </section>
 <footer><a href="${base}/stability">${t("Explore monthly changes", "逐月核对")}</a>
 <a href="${base}/blind">${t("URL-only test", "网址盲测")}</a>
 <a href="${base}/challenge">${t("Check your own estimate →", "核对自己网站的误差 →")}</a>
 <a href="${home}">${t("Dashboard", "返回看板")}</a></footer>
</main></body></html>`;
}
