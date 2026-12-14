import { drawChart, timeLabel } from "./chart.js";
import { readManifest, readReplay } from "./manifest.js";

("use strict");

const byId = (id) => document.getElementById(id);
const ui = Object.fromEntries(
  [
    "dataset",
    "method",
    "quantile",
    "range",
    "play",
    "first",
    "cursor",
    "cursor-label",
    "scope",
    "actual",
    "expected",
    "band-value",
    "observation-time",
    "window-alerts",
    "window-count",
    "points",
    "total-count",
    "alert-count",
    "alert-list",
    "chart-title",
    "chart-subtitle",
    "window-legend",
    "chart",
    "tooltip",
    "benchmark-summary",
    "benchmark-note",
    "result-rows",
    "pipeline-stats",
    "error",
  ].map((id) => [id, byId(id)]),
);

const number = new Intl.NumberFormat("zh-CN", { maximumFractionDigits: 2 });
const format = (value) => number.format(value);
const state = {
  index: null,
  series: null,
  end: 0,
  timer: null,
  request: 0,
  chart: null,
};

async function getJson(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`文件加载失败 (${response.status})`);
  return response.json();
}

function showError(error) {
  ui.error.textContent = error.message;
  ui.error.hidden = false;
}

function span(text, element = "span") {
  const item = document.createElement(element);
  item.textContent = text;
  return item;
}

function updateBenchmark() {
  const { benchmark } = state.index;
  const q = ui.quantile.value;
  const results = benchmark[ui.scope.value];
  const first = Object.values(results)[0][q];
  const scope = ui.scope.value;
  ui["benchmark-summary"].textContent =
    scope === "results"
      ? `${benchmark.series} 条监控序列 · ${format(benchmark.tested_points)} 个测试点 · ${first.events} 个完整标注窗口`
      : `${benchmark.request_series_count} 条请求量序列 · ${first.events} 个完整标注窗口`;
  ui["result-rows"].replaceChildren(
    ...Object.entries(benchmark.methods).map(([key, label]) => {
      const result = results[key][q];
      const row = document.createElement("tr");
      if (key === ui.method.value) row.classList.add("active");
      const values = [
        label,
        `${result.detected} / ${result.events}`,
        result.recall === null ? "—" : `${format(100 * result.recall)}%`,
        format(result.false_events),
        result.false_per_1000 === null ? "—" : format(result.false_per_1000),
        result.delay_minutes === null
          ? "—"
          : `${format(result.delay_minutes)} 分钟`,
      ];
      row.append(
        ...values.map((value, index) => {
          const cell = span(value, index === 0 ? "th" : "td");
          if (index === 0) cell.scope = "row";
          return cell;
        }),
      );
      return row;
    }),
  );
  const { fit, calibration } = benchmark.split;
  const ratio = [fit, calibration, 1 - fit - calibration].map((part) =>
    format(100 * part),
  );
  ui["benchmark-note"].textContent =
    `当前分位数 ${format(100 * Number(q))}%。时间顺序切分为 ${ratio[0]}% 拟合、${ratio[1]}% 校准、${ratio[2]}% 测试。延迟从标注窗口开始计算，连续窗口外告警按一段计。`;
}

function loadPipeline() {
  const etl = state.index.etl;
  const values = [
    [format(etl.raw_rows), "原始行数"],
    [`${format(etl.input_bytes / 1e6)} MB`, "输入压缩体积"],
    [`${format(etl.elapsed_seconds)} 秒`, "读取、聚合与写入耗时"],
    [format(etl.aggregate_rows), "小时 × 站点代码"],
  ];
  ui["pipeline-stats"].replaceChildren(
    ...values.map(([value, title]) => {
      const stat = document.createElement("div");
      stat.append(span(value, "b"), span(title));
      return stat;
    }),
  );
}

function pause() {
  clearInterval(state.timer);
  state.timer = null;
  ui.play.textContent = "▶ 回放";
  ui.play.setAttribute("aria-pressed", "false");
}

function jump(point) {
  if (!state.series) return;
  state.end = Math.max(0, Math.min(state.series.y.length - 1, point));
  updateReplay();
}

function togglePlayback() {
  if (state.timer) return pause();
  if (!state.series) return;
  if (state.end === state.series.y.length - 1) jump(0);
  ui.play.textContent = "Ⅱ 暂停";
  ui.play.setAttribute("aria-pressed", "true");
  state.timer = setInterval(() => {
    jump(state.end + 1);
    if (state.end === state.series.y.length - 1) pause();
  }, 125);
}

async function selectSeries() {
  const request = ++state.request;
  pause();
  ui.error.hidden = true;
  try {
    const descriptor = state.index.series.find(
      (entry) => entry.id === ui.dataset.value,
    );
    const series = readReplay(
      await getJson(`data/${descriptor.file}`),
      descriptor,
      state.index.benchmark,
    );
    if (request !== state.request) return;
    state.series = series;
    series.epochs = series.t.map(Date.parse);
    state.end = series.y.length - 1;
    ui.cursor.max = state.end;
    ui.cursor.disabled = ui.play.disabled = ui.first.disabled = false;
    ui["chart-title"].textContent =
      series.source === "wiki" ? series.title + " 访问量" : series.title;
    ui["window-legend"].hidden = series.windows.length === 0;
    updateReplay();
  } catch (error) {
    if (request === state.request) showError(error);
  }
}

function displayAlerts(visible, series, expected) {
  const fragment = document.createDocumentFragment();
  const recent = visible.slice(-25).reverse();
  for (const point of recent) {
    const button = document.createElement("button");
    button.className = "signal";
    button.type = "button";
    button.setAttribute("aria-current", String(point === state.end));
    const kind = series.y[point] > expected[point] ? "尖峰" : "骤降";
    const date = span(timeLabel(series.t[point]) + " UTC", "time");
    date.dateTime = series.t[point];
    button.append(span(format(series.y[point]), "b"), span(kind, "em"), date);
    button.addEventListener("click", () => {
      pause();
      jump(point);
    });
    fragment.append(button);
  }
  if (!recent.length)
    fragment.append(
      Object.assign(span("当前图表范围内没有告警。", "p"), {
        className: "empty",
      }),
    );
  ui["alert-list"].replaceChildren(fragment);
}

function updateReplay() {
  const { series, end } = state;
  if (!series) return;
  const method = series.methods[ui.method.value];
  const band = method.bands[ui.quantile.value];
  const limit =
    ui.range.value === "all" ? series.y.length : Number(ui.range.value);
  const start = Math.max(0, end - limit + 1);
  const visible = band.alerts.filter((point) => start <= point && point <= end);

  ui.actual.textContent = format(series.y[end]);
  ui.expected.textContent = format(method.expected[end]);
  ui["observation-time"].textContent = timeLabel(series.t[end]) + " UTC";
  ui["band-value"].textContent =
    `${format(band.lo[end])} – ${format(band.hi[end])}`;
  ui["window-alerts"].textContent = format(visible.length);
  ui["window-count"].textContent = `图表共 ${format(end - start + 1)} 个观测点`;
  ui.points.textContent = format(end + 1);
  ui["total-count"].textContent = `测试段共 ${format(series.y.length)} 点`;
  ui["alert-count"].textContent = format(visible.length);
  ui["chart-subtitle"].textContent =
    `${timeLabel(series.t[start])} 至 ${timeLabel(series.t[end])} · UTC`;
  ui.cursor.value = end;
  ui["cursor-label"].textContent =
    `${format(end + 1)} / ${format(series.y.length)}`;
  displayAlerts(visible, series, method.expected);
  ui.tooltip.hidden = true;
  redraw();
}

function redraw() {
  if (!state.series) return;
  state.chart = drawChart(
    ui.chart,
    state.series,
    state.end,
    ui.method.value,
    ui.quantile.value,
    ui.range.value,
  );
}

function hoverChart(event) {
  const layout = state.chart;
  if (!layout || !state.series) return;
  const { start, end, box, x, method, band } = layout;
  if (event.offsetX < box.left || event.offsetX > box.right) {
    ui.tooltip.hidden = true;
    return;
  }
  let nearest = start;
  for (let i = start + 1; i <= end; i++) {
    if (Math.abs(x(i) - event.offsetX) < Math.abs(x(nearest) - event.offsetX))
      nearest = i;
  }
  const { series } = state;
  ui.tooltip.textContent = [
    timeLabel(series.t[nearest]) + " UTC",
    `观测  ${format(series.y[nearest])}`,
    `预期  ${format(method.expected[nearest])}`,
    `区间  ${format(band.lo[nearest])} – ${format(band.hi[nearest])}`,
    band.alerts.includes(nearest) ? "触发告警" : "区间内",
  ].join("\n");
  ui.tooltip.hidden = false;
  ui.tooltip.style.left =
    Math.max(
      0,
      Math.min(
        event.offsetX + 12,
        ui.chart.clientWidth - ui.tooltip.offsetWidth,
      ),
    ) + "px";
  ui.tooltip.style.top =
    Math.max(
      0,
      Math.min(
        event.offsetY + 15,
        ui.chart.clientHeight - ui.tooltip.offsetHeight,
      ),
    ) + "px";
}

function option(parent, value, title) {
  const element = span(title, "option");
  element.value = value;
  parent.append(element);
}

async function initialize() {
  state.index = readManifest(await getJson("data/index.json"));
  const {
    benchmark,
    sources,
    series,
    default_series: defaultSeries,
  } = state.index;
  for (const [source, title] of Object.entries(sources)) {
    const group = document.createElement("optgroup");
    group.label = title;
    for (const item of series.filter(
      (candidate) => candidate.source === source,
    )) {
      option(group, item.id, item.title);
    }
    ui.dataset.append(group);
  }
  for (const [method, label] of Object.entries(benchmark.methods))
    option(ui.method, method, label);
  for (const threshold of benchmark.thresholds)
    option(ui.quantile, threshold, `${format(100 * Number(threshold))}%`);
  ui.method.value = benchmark.default_method;
  ui.quantile.value = benchmark.operating_point;
  ui.dataset.value = defaultSeries;
  const requestOption = ui.scope.querySelector('[value="request_series"]');
  requestOption.disabled = benchmark.request_series_count === 0;
  document.getElementById("benchmark-category").textContent =
    `NAB · ${benchmark.nab_category}`;
  updateBenchmark();
  loadPipeline();
  await selectSeries();
}

ui.dataset.addEventListener("change", selectSeries);
ui.method.addEventListener("change", () => {
  updateReplay();
  updateBenchmark();
});
ui.quantile.addEventListener("change", () => {
  updateReplay();
  updateBenchmark();
});
ui.range.addEventListener("change", updateReplay);
ui.scope.addEventListener("change", updateBenchmark);
ui.play.addEventListener("click", togglePlayback);
ui.first.addEventListener("click", () => {
  pause();
  jump(0);
});
ui.cursor.addEventListener("input", () => {
  pause();
  jump(Number(ui.cursor.value));
});
ui.chart.addEventListener("pointermove", hoverChart);
ui.chart.addEventListener("pointerleave", () => {
  ui.tooltip.hidden = true;
});
new ResizeObserver(redraw).observe(ui.chart.parentNode);
initialize().catch(showError);
