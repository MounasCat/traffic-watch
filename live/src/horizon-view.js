import { ui, locale } from "./locale.js";
import {
  horizons,
  predict,
  parseDays,
  requiredDays,
  reportDays,
} from "./horizon-model.js";
import { setDigits } from "./showcase/digits.js";
const num = (v) => Math.round(v).toLocaleString(locale);
const pct = (v) => (v * 100).toFixed(1) + "%";
const factor = (v) => (1 + v).toFixed(3) + ui(" 倍");
const methods = {
  stack: ui("稳健加权"),
  bayes: ui("贝叶斯组合"),
  previous: ui("沿用上期"),
  weekday: ui("星期中位数"),
  recent: ui("近一周均值"),
  median: ui("四周中位数"),
  damped: ui("短期趋势修正"),
};

export function renderOutlook(root, report) {
  const series = reportDays(report);
  root.hidden = !series;
  const body = root.querySelector("div");
  body.replaceChildren();
  if (!series) return;
  const doc = root.ownerDocument;
  const title = root.querySelector("summary");
  title.textContent = ui("从 ") + series.end + ui(" 之后开始预测 · 参考值");
  const description = doc.createElement("p");
  description.textContent = ui(
    "使用上方来源截至该日的连续日 PV，以稳健加权法外推。区间仅在 Wikimedia 校准，其他网站的误差未知。",
  );
  body.append(description);
  for (const h of [1, 7, 30]) {
    const result = predict(series.days, h);
    if (!result) continue;
    const row = doc.createElement("p");
    row.textContent =
      h +
      ui(" 天合计约 ") +
      num(result.estimate) +
      ui(" PV · 参考范围 ") +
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
 <div class="hz-head"><h2>${ui("接下来，能有多少浏览量？")}</h2>
 <div class="hz-tabs" role="group" aria-label="${ui("预测天数")}">
 <button type="button">${ui("1 天")}</button><button type="button">${ui("7 天")}</button><button type="button">${ui("30 天")}</button></div></div>
 <div class="hz-inputs"><select id="hz-source" aria-label="${ui("历史数据")}">
 <option value="0">${ui("中文维基百科")}</option><option value="1">${ui("英文维基百科")}</option><option value="2">${ui("德语维基词典")}</option><option value="me">${ui("粘贴我的日 PV")}</option></select>
 <select id="hz-method" aria-label="${ui("预测算法")}"><option value="stack">${ui("稳健加权")}</option><option value="auto">${ui("自动选模")}</option><option value="bayes">${ui("贝叶斯组合")}</option></select></div>
 <div id="hz-custom" hidden>
 <label for="hz-input"></label>
 <textarea id="hz-input" maxlength="52000" rows="5" autocomplete="off" spellcheck="false" placeholder="${ui("每天一行，从早到晚，不带千位分隔符")}"></textarea>
 <p>${ui("最多 3,660 天。请确认日期连续，漏报不能填 0。只在本机试算。")}</p></div>
 <div id="hz-error" role="alert" hidden></div>
 <div class="hz-result" id="hz-output" aria-live="polite">
 <div><p id="hz-period"></p><strong id="hz-estimate"></strong>
 <p id="hz-range"></p><p id="hz-check"></p></div>
 <div class="hz-chart"><svg viewBox="0 0 336 94" role="img" aria-label="${ui("最近四周每日浏览量变化")}"><path fill="none" stroke="currentColor" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/></svg><p id="hz-history"></p></div></div>
 <div><p id="hz-why"></p><a id="hz-proof" target="_blank" rel="noopener noreferrer">${ui("查看 Wikimedia 日数据 ›")}</a></div>
 <details><summary>${ui("查看留出站点的误差与区间覆盖率")}</summary>
 <p id="hz-eval"></p><p id="hz-detail"></p><p>${ui("误差倍数取（预测 + 1）和（实测 + 1）中较大值除以较小值，越接近 1 越好。区间以 90% 为目标，校准和评测只使用 Wikimedia。示例只演示时间回测，未必属于留出语言。跨站使用时，覆盖率未知。")}</p></details>`;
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
      ui("至少 ") + n + ui(" 个完整日的 PV，取最后 ") + n + ui(" 天。");
    const result = predict(days, h, method);
    get("error").hidden = !!result;
    get("output").hidden = !result;
    get("why").hidden = !result;
    get("error").textContent = days
      ? ui("还需 ") + Math.max(0, n - days.length) + ui(" 天数据。")
      : ui("每行请输入一个 0 至 1 万亿的整数，行间不留空。");
    const scores = spec.methods[method];
    get("eval").textContent =
      spec.start +
      ui(" 至 ") +
      spec.end +
      ui("，按语言留出 ") +
      spec.languages +
      ui(" 个语种、") +
      spec.sites +
      ui(" 个站点，滚动 ") +
      spec.windows +
      ui(" 期，共 ") +
      num(spec.rows) +
      ui(" 个站点窗口。");
    get("detail").textContent =
      ui("中位误差 ") +
      factor(scores.median) +
      ui("，沿用上期为 ") +
      factor(spec.methods.previous.median) +
      ui("。第 90 百分位误差 ") +
      factor(scores.p90) +
      ui("，区间覆盖率 ") +
      pct(spec.coverage[method]) +
      ui("。") +
      (scores.median > spec.methods.previous.median
        ? ui("该策略的中位误差高于基线。")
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
            ui(" 至 ") +
            spec.end) + ui(" · 历史回测")
      : ui("输入结束后 ") + h + ui(" 天 · 试算");
    setDigits(get("estimate"), num(result.estimate) + " PV");
    get("range").textContent =
      ui("合计参考范围 ") + num(result.lower) + " – " + num(result.upper);
    get("check").textContent = sample
      ? ui("同期实测 ") + num(sample.actual) + " PV"
      : ui("其他类型网站尚未校准。");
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
      ui("前 28 天 · 日均 ") +
      num(recent.reduce((a, b) => a + b, 0) / 28) +
      " PV";
    get("why").textContent =
      (sample ? sample.host + " · " : "") +
      [ui("低"), ui("中"), ui("高")][result.group] +
      ui("波动 · ") +
      (method === "auto" ? ui("自动选择了") : "") +
      methods[result.method] +
      ui("。") +
      (method === "auto"
        ? ui("按验证期误差选择，未来表现可能改变。")
        : method === "bayes"
          ? ui("综合本站过去各期的表现与同组站点的历史胜率。")
          : ui("综合上期、星期规律和近期变化，按波动程度分配权重。"));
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
