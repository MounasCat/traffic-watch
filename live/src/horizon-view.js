import {
  horizons,
  predict,
  parseDays,
  requiredDays,
  reportDays,
} from "./horizon-model.js";
import { setDigits } from "./showcase/digits.js";
const num = (v) => Math.round(v).toLocaleString("zh-CN");
const pct = (v) => (v * 100).toFixed(1) + "%";
const factor = (v) => (1 + v).toFixed(3) + " 倍";
const methods = {
  stack: "稳健加权",
  bayes: "贝叶斯组合",
  previous: "沿用上期",
  weekday: "星期中位数",
  recent: "近一周均值",
  median: "四周中位数",
  damped: "短期趋势修正",
};

export function renderOutlook(root, report) {
  const series = reportDays(report);
  root.hidden = !series;
  const body = root.querySelector("div");
  body.replaceChildren();
  if (!series) return;
  const doc = root.ownerDocument;
  const title = root.querySelector("summary");
  title.textContent = "从 " + series.end + " 之后开始预测 · 参考值";
  const description = doc.createElement("p");
  description.textContent =
    "使用上方来源截至该日的连续日 PV，以稳健加权法外推。区间仅在 Wikimedia 校准，其他网站的误差未知。";
  body.append(description);
  for (const h of [1, 7, 30]) {
    const result = predict(series.days, h);
    if (!result) continue;
    const row = doc.createElement("p");
    row.textContent =
      h +
      " 天合计约 " +
      num(result.estimate) +
      " PV · 参考范围 " +
      num(result.lower) +
      " – " +
      num(result.upper);
    body.append(row);
  }
}
export function setupHorizons(doc) {
  const root = doc.getElementById("horizon-study");
  if (!root) return;
  root.innerHTML = `
 <div class="hz-head"><h2>接下来，能有多少浏览量？</h2>
 <div class="hz-tabs" role="group" aria-label="预测天数">
 <button type="button">1 天</button><button type="button">7 天</button><button type="button">30 天</button></div></div>
 <div class="hz-inputs"><select id="hz-source" aria-label="历史数据">
 <option value="0">中文维基百科</option><option value="1">英文维基百科</option><option value="2">德语维基词典</option><option value="me">粘贴我的日 PV</option></select>
 <select id="hz-method" aria-label="预测算法"><option value="stack">稳健加权</option><option value="auto">自动选模</option><option value="bayes">贝叶斯组合</option></select></div>
 <div id="hz-custom" hidden>
 <label for="hz-input"></label>
 <textarea id="hz-input" maxlength="52000" rows="5" autocomplete="off" spellcheck="false" placeholder="每天一行，从早到晚，不带千位分隔符"></textarea>
 <p>最多 3,660 天。请确认日期连续，漏报不能填 0。只在本机试算。</p></div>
 <div id="hz-error" role="alert" hidden></div>
 <div class="hz-result" id="hz-output" aria-live="polite">
 <div><p id="hz-period"></p><strong id="hz-estimate"></strong>
 <p id="hz-range"></p><p id="hz-check"></p></div>
 <div class="hz-chart"><svg viewBox="0 0 336 94" role="img" aria-label="最近四周每日浏览量变化"><path fill="none" stroke="currentColor" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/></svg><p id="hz-history"></p></div></div>
 <div><p id="hz-why"></p><a id="hz-proof" target="_blank" rel="noopener noreferrer">查看 Wikimedia 日数据 ›</a></div>
 <details><summary>查看留出站点的误差与区间覆盖率</summary>
 <p id="hz-eval"></p><p id="hz-detail"></p><p>误差倍数取（预测 + 1）和（实测 + 1）中较大值除以较小值，越接近 1 越好。区间以 90% 为目标，校准和评测只使用 Wikimedia。示例只演示时间回测，未必属于留出语言。跨站使用时，覆盖率未知。</p></details>`;
  const get = (key) => doc.getElementById("hz-" + key);
  const tabs = root.querySelector(".hz-tabs");
  let h = 7;
  function refresh() {
    const spec = horizons[h],
      method = get("method").value;
    const sample = spec.examples[get("source").value];
    const days = sample?.history ?? parseDays(get("input").value);
    const n = requiredDays(h, method);
    get("custom").hidden = !!sample;
    root.querySelector("label").textContent =
      "至少 " + n + " 个完整日的 PV，取最后 " + n + " 天。";
    const result = predict(days, h, method);
    get("error").hidden = !!result;
    get("output").hidden = !result;
    get("why").hidden = !result;
    get("error").textContent = days
      ? "还需 " + Math.max(0, n - days.length) + " 天数据。"
      : "每行请输入一个 0 至 1 万亿的整数，行间不留空。";
    const scores = spec.methods[method];
    get("eval").textContent =
      spec.start +
      " 至 " +
      spec.end +
      "，按语言留出 " +
      spec.languages +
      " 个语种、" +
      spec.sites +
      " 个站点，滚动 " +
      spec.windows +
      " 期，共 " +
      num(spec.rows) +
      " 个站点窗口。";
    get("detail").textContent =
      "中位误差 " +
      factor(scores.median) +
      "，沿用上期为 " +
      factor(spec.methods.previous.median) +
      "。第 90 百分位误差 " +
      factor(scores.p90) +
      "，区间覆盖率 " +
      pct(spec.coverage[method]) +
      "。" +
      (scores.median > spec.methods.previous.median
        ? "该策略的中位误差高于基线。"
        : "");
    get("proof").hidden = !sample;
    if (!result) return;
    if (sample) {
      const stamp = (ms) =>
        new Date(ms).toISOString().slice(0, 10).replaceAll("-", "") + "00";
      const end = Date.parse(spec.end);
      get("proof").href =
        "https://wikimedia.org/api/rest_v1/metrics/pageviews/aggregate/" +
        sample.host +
        "/all-access/user/daily/" +
        stamp(end - (sample.history.length + h - 1) * 86400000) +
        "/" +
        stamp(end);
    }
    get("period").textContent = sample
      ? (h === 1
          ? spec.end
          : new Date(Date.parse(spec.end) - (h - 1) * 86400000)
              .toISOString()
              .slice(0, 10) +
            " 至 " +
            spec.end) + " · 历史回测"
      : "输入结束后 " + h + " 天 · 试算";
    setDigits(get("estimate"), num(result.estimate) + " PV");
    get("range").textContent =
      "合计参考范围 " + num(result.lower) + " – " + num(result.upper);
    get("check").textContent = sample
      ? "同期实测 " + num(sample.actual) + " PV"
      : "其他类型网站尚未校准。";
    const recent = days.slice(-28),
      min = Math.min(...recent),
      max = Math.max(...recent);
    root
      .querySelector("path")
      .setAttribute(
        "d",
        recent
          .map(
            (v, i) =>
              (i ? "L" : "M") +
              (3 + (i * 330) / 27) +
              " " +
              (max === min ? 47 : 88 - (82 * (v - min)) / (max - min)),
          )
          .join(" "),
      );
    get("history").textContent =
      "前 28 天 · 日均 " + num(recent.reduce((a, b) => a + b, 0) / 28) + " PV";
    get("why").textContent =
      (sample ? sample.host + " · " : "") +
      ["低", "中", "高"][result.group] +
      "波动 · " +
      (method === "auto" ? "自动选择了" : "") +
      methods[result.method] +
      "。" +
      (method === "auto"
        ? "按验证期误差选择，未来表现可能改变。"
        : method === "bayes"
          ? "综合本站过去各期的表现与同组站点的历史胜率。"
          : "综合上期、星期规律和近期变化，按波动程度分配权重。");
  }
  const buttons = [...tabs.querySelectorAll("button")];
  function choose(index) {
    h = [1, 7, 30][index];
    tabs.style.setProperty("--hz-index", index);
    buttons.forEach((button, i) =>
      button.setAttribute("aria-pressed", String(index === i)),
    );
    refresh();
  }
  buttons.forEach((button, i) =>
    button.addEventListener("click", () => choose(i)),
  );
  for (const key of ["method", "source"])
    get(key).addEventListener("change", refresh);
  get("input").addEventListener("input", refresh);
  choose(1);
}
