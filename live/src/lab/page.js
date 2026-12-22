// All interpolated content is static application copy. User data is rendered
// later through DOM text nodes, and is never included in document metadata.
export function labPage(language, offline = false) {
  const en = language === "en";
  const t = (english, chinese) => (en ? english : chinese);
  const selfCheck = offline
    ? t("traffic-watch-check-en.html", "traffic-watch-check.html")
    : t("/en/challenge", "/challenge");
  const home = offline
    ? t("traffic-watch-en.html", selfCheck)
    : t("/en", "/?lang=zh");
  const other = offline
    ? t("traffic-watch-batch.html", "traffic-watch-batch-en.html")
    : t("/lab", "/en/lab");
  const docs =
    "https://github.com/MounasCat/traffic-watch/blob/main/docs/v30.md";
  const tag = t("zh-CN", "en");
  const name = t("Traffic Watch", "流量观察");
  const csvInput = (id) =>
    `<label class="pick" for="${id}">${t("Open file", "选择文件")}<input id="${id}" type="file" accept=".csv,.txt,text/csv,text/plain"></label>`;
  const sectionActions = (key) => `<div class="input-tools">
    <button type="button" id="${key}-sample" class="text-button">${t("Load example", "填入示例")}</button>
    ${csvInput(key + "-file")}
    <button type="button" id="${key}-clear" class="text-button">${t("Clear", "清空")}</button>
  </div>`;
  const output = (
    key,
  ) => `<p aria-live="polite" role="status" id="${key}-message" class="message"></p>
  <section class="results" aria-labelledby="${key}-title" hidden id="${key}-results">
    <div class="result-head">
      <h2 tabindex="-1" id="${key}-title">${key === "audit" ? t("Snapshot results", "快照核验结果") : t("Next month", "下月预测")}</h2>
      <button id="${key}-export" type="button">${t("Download CSV", "下载 CSV")}</button>
    </div>
    <div id="${key}-content"></div>
  </section>`;

  return `<!doctype html>
<html lang="${language}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#f5f5f7">
<!-- metadata -->
<script src="/theme.js"></script>
<link rel="stylesheet" href="/style.css">
<link rel="stylesheet" href="/lab.css">
<script src="/language.js" defer></script>
<script src="/lab.js" defer></script>
</head>
<body>
<header>
  <a class="brand" href="${home}">
    <svg width="32" height="32" viewBox="0 0 40 40" aria-hidden="true">
      <rect width="40" height="40" rx="11" fill="#0068db"/>
      <path d="M9.5 23v7m7-16v16m7-21v21m7-12v12" fill="none" stroke="white" stroke-linecap="round" stroke-width="4.5"/>
    </svg>${name}
  </a>
  <nav aria-label="${t("Navigation", "主导航")}">
    ${offline ? "" : `<a href="${t("/en/dashboard", "/?lang=zh")}">${t("Dashboard", "看板")}</a>`}
    <a href="${selfCheck}">${t("Self-check", "单站实测")}</a>
    <a id="other-language" href="${other}" data-language="${tag}" lang="${tag}" hreflang="${tag}">${t("中文", "English")}</a>
  </nav>
</header>
<main>
  <div class="intro">
    <div class="eyebrow"><span></span>${offline ? t("Offline tools", "离线工具") : t("Site owner tools", "站长工具")}</div>
    <h1>${t("Check and forecast pageviews", "核对与预测网站浏览量")}</h1>
    <p>${t("Compare sites with your own analytics or forecast next month from daily pageviews.", "用自己的统计核对多个网站的估算，或根据逐日浏览量预测下个月。")}</p>
  </div>
  <noscript>${t("Enable JavaScript to run these tools.", "请启用 JavaScript 使用工具。")}</noscript>
  <nav class="modes" aria-label="${t("Choose a tool", "选择工具")}">
    <button id="audit-tab" type="button" aria-controls="audit" aria-pressed="true">${t("Batch check", "批量核验")}</button>
    <button id="forecast-tab" type="button" aria-controls="forecast" aria-pressed="false">${t("Monthly forecast", "月度预测")}</button>
  </nav>
  <section id="audit" aria-labelledby="audit-heading">
    <div class="workbench">
      <form id="audit-form" autocomplete="off">
        <h2 id="audit-heading">${t("Compare up to 20 sites", "最多核对 20 个网站")}</h2>
        <p id="audit-hint">${t("Enter one hostname per line. To score estimates, use four CSV columns with inclusive dates.", "每行一个域名。要核验误差，请按下面四列填入 CSV，起止日期均包含在内。")}</p>
        <div class="field-row"><label for="audit-text">${t("Websites or CSV", "网址或 CSV")}</label>${sectionActions("audit")}</div>
        <textarea rows="6" id="audit-text" spellcheck="false" autocapitalize="none" autocorrect="off" aria-describedby="audit-hint audit-privacy" placeholder="host,start,end,pv&#10;blog.diqigan.cn,2026-11-01,2026-11-30,3000"></textarea>
        <p hidden id="audit-example" class="example">${t("Illustrative counts. Replace them with your own before drawing conclusions.", "示例中的后台数字为模拟值。请换成自己的数据后再评估。")}</p>
        <div class="actions"><button class="primary" type="submit" id="audit-run">${t("Check sites", "开始核验")}</button>
          <button id="audit-cancel" type="button" hidden>${t("Cancel", "取消")}</button>
        </div>
        <p class="privacy" id="audit-privacy">${offline ? t("Offline. Your hostnames and counts stay on this device.", "离线模式，域名和浏览量均留在本机。") : t("Only hostnames are sent when you check. Your file, dates and pageviews stay in this tab.", "点击核验后只发送域名，文件、统计日期和真实 PV 留在当前页面。")}</p>
      </form>
      <aside>
        <h3>${t("What can be scored?", "哪些结果可以评分？")}</h3>
        <ul>
          <li>${t("Use whole-site pageviews for the same host, dates and time zone. Exclude visits and visitors.", "使用相同主机、日期和时区的全站 PV。访问次数和访客数不可代替 PV。")}</li>
          <li>${t("Reported figures stay separate. A range without a point counts only toward interval coverage.", "公开实测单列。只有区间的结果仅检查覆盖率。")}</li>
          <li>${t("A factor of 1 is exact. A hit must be strictly below 1.8×. Zero has no finite ratio.", "误差 1 倍表示完全一致。严格小于 1.8 倍才算达标。零值不计算倍数。")}</li>
        </ul>
        <a href="${docs}${en ? "" : "#中文使用说明"}">${t("Data format and examples", "数据格式与示例")} ↗</a>
      </aside>
    </div>
    ${output("audit")}
  </section>
  <section id="forecast" aria-labelledby="forecast-heading" hidden>
    <div class="workbench">
      <form id="forecast-form" autocomplete="off">
        <h2 id="forecast-heading">${t("Forecast from daily traffic", "用逐日流量预测")}</h2>
        <p id="forecast-hint">${t("Choose one completed month. Paste one daily total per line in order, or a date,pv CSV file. Enter 0 for a day with no views.", "选择一个完整的历史月份。按日期顺序每天一行填写 PV，或使用 date,pv 两列 CSV。确实没有浏览量时填 0。")}</p>
        <label for="forecast-month">${t("Source month", "数据月份")}</label>
        <input type="month" id="forecast-month" inputmode="numeric" placeholder="YYYY-MM">
        <div class="field-row"><label for="forecast-text">${t("Daily PV", "每日 PV")}</label>${sectionActions("forecast")}</div>
        <textarea rows="6" id="forecast-text" spellcheck="false" aria-describedby="forecast-hint forecast-privacy" placeholder="date,pv&#10;2026-11-01,96&#10;2026-11-02,108"></textarea>
        <p hidden id="forecast-example" class="example">${t("Illustrative daily counts for a complete month.", "此处使用一个完整月份的模拟日值。")}</p>
        <div class="actions"><button id="forecast-run" class="primary" type="submit">${t("Forecast next month", "预测下月")}</button></div>
        <p id="forecast-privacy" class="privacy">${t("The forecast runs locally. No domain or upload is needed.", "预测在本地计算，无需域名或上传数据。")}</p>
      </form>
      <aside>
        <h3>${t("How it works", "预测方法")}</h3>
        <p>${t("Each weekday uses the last four observations for that weekday. More recent weeks carry more weight.", "对每个星期几，用最近四周对应日的实际 PV 计算，近期数据的权重更高。")}</p>
        <div class="weights" aria-hidden="true"><span>1</span><span>1</span><span>2</span><span>4</span></div>
        <p>${t("Weights from oldest to newest are 1, 1, 2 and 4. The forecast follows the next month’s calendar.", "从最早到最近的周权重依次为 1、1、2、4，按下月实际日历汇总。")}</p>
        <p>${t("This pattern cannot anticipate outages, campaigns or a sudden change in demand.", "此方法无法预知停机、营销活动或需求突变。")}</p>
        <a href="https://github.com/MounasCat/traffic-watch/blob/main/docs/weekday-forecast.md">${t("Review the method", "查看回测与计算过程（英文）")} ↗</a>
      </aside>
    </div>
    ${output("forecast")}
  </section>
</main>
<footer>
  <span>${t("UTF-8 files up to 64 KiB. Downloaded CSV files may contain your private counts.", "支持不超过 64 KiB 的 UTF-8 文件。导出的 CSV 可能含有你的真实浏览量。")}</span>
  <a href="https://github.com/MounasCat/traffic-watch/releases/latest">${t("Offline downloads", "离线下载")} ↗</a>
</footer>
</body></html>`;
}
