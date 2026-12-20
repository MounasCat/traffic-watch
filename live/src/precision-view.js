import results from "./data/precision.json" with { type: "json" };
import { example, dailyForecast, sectors } from "./daily-predict.js";
import { setDigits } from "./showcase/digits.js";

const groups = {
  fixed: [
    "县区门户 · 固定 3 个参考站",
    "blend",
    "每个地市预先指定三个提供年报的县区，另外的站点只用于检验。基础模型未见该省，校正需要同年的当地实测。",
  ],
  near: [
    "县区门户 · 逐站留出",
    "blend",
    "每次排除目标及共用根域的站点，再用至少三个同地市年报校正。站点轮流提供参考，与固定参考组有重叠。",
  ],
  cn: [
    "国内门户 · 无当地年报",
    "robust",
    "按省份整体留出，使用同期链接、域名规模和历史排名。只统计落在训练排名范围内的门户。",
  ],
  fr: [
    "法国网站 · 月度估算",
    "ensemble",
    "2026 年 11 月 ACPM 单域名网站。按品牌留出，使用公开信号，未输入访问次数。",
  ],
  cz: [
    "捷克计数器 · 次日预测",
    "cat",
    "用其他站点 12 月 12 至 15 日的记录训练，再用留出站点的前三日数据预测 2026 年 12 月 16 日。只验证了一个目标日。",
  ],
};
const labels = {
  base: "基准方法",
  ridge: "岭回归",
  robust: "中位数回归",
  trees: "极端随机树",
  cat: "CatBoost",
  iclOriginal: "TabICL · 原始特征",
  icl: "TabICL · 扩展特征",
  ensemble: "三模型中位数",
  local: "当地年报中位数",
  shift: "当地偏差校正",
  blend: "当地数据融合",
};
const ratio = (n) => n.toFixed(3) + " 倍";
const percent = (n) => (100 * n).toFixed(1) + "%";
const format = (n) => n.toLocaleString("zh-CN");

function fill(select, options) {
  select.replaceChildren(
    ...options.map(([key, text]) => new Option(text, key)),
  );
}
function scoreCard(id) {
  return `<div class="pr-card" id="${id}"><span></span><strong></strong><div>90 分位误差 <b></b></div><div>两倍以内 <b></b></div></div>`;
}

export function setupPrecision(doc) {
  const panel = doc.getElementById("precision-study");
  panel.innerHTML = `
    <div class="pr-head"><h2>哪种方法更准？</h2><select id="pr-task" aria-label="选择评测任务"></select></div>
    <p class="pr-dim" id="pr-context"></p>
    <div class="pr-head"><h3 id="pr-size"></h3><select id="pr-method" aria-label="对比算法"></select></div>
    <div class="pr-pair" aria-live="polite">${scoreCard("pr-before")}${scoreCard("pr-after")}</div>
    <p id="pr-finding"></p>
    <p class="pr-dim" id="pr-limit"></p>
    <div class="pr-review"><div class="pr-head"><h3>核对单个网站</h3><select id="pr-host" aria-label="查看留出网站"></select></div>
      <div id="pr-actual" aria-live="polite"></div><a id="pr-source" rel="noopener noreferrer" target="_blank">核对实测来源 ›</a>
    </div>
    <details id="pr-calculator"><summary>用自己的数据预测次日浏览量</summary>
      <p class="pr-dim">按时间顺序填入同一口径的三个完整自然日。访问次数指会话数。CatBoost 在本机计算，输入不会上传。</p>
      <div class="pr-head"><select id="pr-sector" aria-label="预测行业"></select><button id="pr-example" type="button">载入同行业示例</button></div>
      <form id="pr-form" autocomplete="off">
        <div class="pr-days"><span>日期</span><span>访问次数</span><span>浏览量 PV</span>
        ${["第一天", "第二天", "第三天"].map((day) => `<span>${day}</span>` + ["访问次数", "浏览量"].map((field) => `<input aria-label="${day + field}" type="number" min="1" step="1" inputmode="numeric" required>`).join("")).join("")}</div>
        <button type="submit">预测第四天</button>
      </form>
      <div id="pr-out" role="status"></div>
      <p id="pr-industry" class="pr-dim"></p>
      <p class="pr-dim">暂供试算。样本来自捷克 TOPlist 七类计数器，不能推断其他国家、节假日或长期预测的精度。空白和零值不参与训练。</p>
    </details>`;
  const get = (k) => doc.getElementById("pr-" + k);
  const task = get("task"),
    choice = get("method"),
    site = get("host");
  fill(
    task,
    Object.entries(groups).map(([id, [name]]) => [id, name]),
  );
  function card(id, name, metric) {
    const box = get(id);
    box.querySelector("span").textContent = name + " · 中位误差";
    setDigits(box.querySelector("strong"), ratio(metric.median));
    const [p, w] = box.querySelectorAll("b");
    setDigits(p, ratio(metric.p90));
    setDigits(w, percent(metric.within2));
  }
  function selectSite() {
    const { rows, fields } = results[task.value];
    const record = rows[Number(site.value)],
      actual = record[1];
    get("source").href = results[task.value].sources[Number(site.value)];
    const value = record[2 + fields.indexOf(choice.value)];
    const text =
      "实测 " +
      format(actual) +
      " PV · 基准 " +
      format(record[2]) +
      " PV · " +
      labels[choice.value] +
      " " +
      format(value) +
      " PV";
    get("actual").textContent =
      text +
      "。" +
      (record.at(-2) ? "参考 " + record.at(-2) + " 站。" : "") +
      (record.at(-1) ? sectors[record.at(-1)] + "类。" : "");
  }
  function refresh() {
    const key = task.value,
      model = choice.value;
    const { methods, ci } = results[key];
    const a = methods.base,
      b = methods[model];
    const [lo, hi] = ci[model];
    card(
      "before",
      key === "cz" ? "沿用昨日 PV" : key === "fr" ? "原行业模型" : "跨省岭回归",
      a,
    );
    card("after", labels[model], b);
    const change = b.median / a.median - 1;
    const tail =
      b.p90 > a.p90
        ? "90 分位误差增大，部分网站偏差更重。"
        : "90 分位误差为 " + ratio(b.p90) + "。";
    get("finding").textContent =
      (change === 0
        ? "中位误差相同"
        : "中位误差倍数" +
          (change < 0 ? "下降 " : "上升 ") +
          percent(Math.abs(change))) +
      "。" +
      tail;
    get("limit").textContent =
      "误差越接近 1 倍越好。两倍以内指估算为实测的 0.5 至 2 倍。配对重采样的误差比 95% 区间为 " +
      lo.toFixed(3) +
      " – " +
      hi.toFixed(3) +
      "。" +
      (lo <= 1 && hi >= 1
        ? "区间包含 1，暂不能确认稳定差异。"
        : "该结果仅适用于这组留出样本。");
    selectSite();
  }
  function switchTask() {
    const key = task.value;
    const { fields, rows } = results[key];
    get("context").textContent = groups[key][2];
    get("size").textContent =
      rows.length + " 个" + (key === "cz" ? "计数器" : "网站") + " · 同组对比";
    fill(
      choice,
      fields.filter((k) => k !== "base").map((k) => [k, labels[k]]),
    );
    choice.value = groups[key][1];
    fill(
      site,
      rows
        .map((r, i) => [String(i), r[0]])
        .sort((a, b) => a[1].localeCompare(b[1], "en")),
    );
    refresh();
  }
  task.addEventListener("change", switchTask);
  choice.addEventListener("change", refresh);
  site.addEventListener("change", selectSite);
  switchTask();
  const sector = get("sector"),
    form = get("form"),
    inputs = [...form.querySelectorAll("input")],
    out = get("out");
  fill(sector, Object.entries(sectors));
  const reset = () => {
    out.textContent = "";
  };
  function industry() {
    const row = results.cz.industries[sector.value];
    get("industry").textContent =
      sectors[sector.value] +
      " · " +
      row.n +
      " 个计数器回测。CatBoost 中位误差 " +
      ratio(row.cat) +
      "，沿用前一天为 " +
      ratio(row.base) +
      "。" +
      (row.cat > row.base ? "该行业的简单基准表现更好。" : "");
  }
  function load() {
    industry();
    const r = example(sector.value);
    inputs.forEach((v, i) => {
      v.value = r.days[Math.floor(i / 2)][i % 2];
    });
    out.textContent =
      "示例取自 TOPlist #" + r.code + "，2026 年 12 月 14 至 16 日。";
  }
  get("example").addEventListener("click", load);
  sector.addEventListener("change", () => {
    industry();
    form.reset();
    reset();
  });
  form.addEventListener("input", reset);
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const days = [0, 2, 4].map((i) => [
      inputs[i].valueAsNumber,
      inputs[i + 1].valueAsNumber,
    ]);
    const r = dailyForecast(sector.value, days);
    out.textContent =
      r.error ?? "第四天预测约 " + format(r.estimate) + " PV · 模型估算";
  });
  load();
}
