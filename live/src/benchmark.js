import { setDigits, setMetricRows } from "./showcase/digits.js";
import benchmark from "./data/benchmark.json" with { type: "json" };

export function forecastErrors(series) {
  const samples = Object.values(series);
  const total = samples.reduce((sum, row) => sum + row.views, 0);
  return Object.entries(benchmark.methods).map(([key, label]) => {
    const error = samples.reduce(
      (sum, row) => sum + row.absolute_error[key],
      0,
    );
    return { label, percent: total ? (100 * error) / total : null };
  });
}

export function setupBenchmark() {
  const get = (id) => document.getElementById(id);
  const scope = get("experiment-scope");
  const quantile = get("experiment-threshold");
  const wiki = benchmark.wiki_forecasts;
  for (const key of Object.keys(wiki)) {
    scope.add(new Option(key.slice(5) + ".org", key));
  }
  for (const q of benchmark.thresholds)
    quantile.add(new Option(Number(q) * 100 + "%", q));
  quantile.value = benchmark.operating_point;

  function render() {
    const mode = scope.value;
    const anomaly = mode === "results" || mode === "request_series";
    get("threshold-control").hidden = !anomaly;
    get("forecast-bars").hidden = anomaly;
    get("detection-table").hidden = !anomaly;
    if (!anomaly) {
      const selection = mode === "wiki" ? wiki : { [mode]: wiki[mode] };
      const count = Object.values(selection).reduce(
        (sum, row) => sum + row.points,
        0,
      );
      const errors = forecastErrors(selection);
      const max = Math.max(1, ...errors.map((item) => item.percent ?? 0));
      get("experiment-note").textContent =
        `Wikimedia · ${count.toLocaleString("zh-CN")} 个测试小时点。预测下一小时浏览量，误差为绝对误差总和除以实际浏览量总和（WAPE），越低越好。`;
      const bars = get("forecast-bars");
      errors.forEach(({ label, percent }, i) => {
        let row = bars.children[i];
        if (!row) {
          row = document.createElement("div");
          const name = document.createElement("span");
          name.textContent = label;
          const bar = document.createElement("progress");
          bar.setAttribute("aria-hidden", "true");
          row.append(name, bar, document.createElement("strong"));
          bars.append(row);
        }
        const [, bar, amount] = row.children;
        bar.max = max;
        bar.value = percent ?? 0;
        setDigits(amount, percent === null ? "—" : percent.toFixed(2) + "%");
      });
      return;
    }
    const count =
      mode === "results" ? benchmark.series : benchmark.request_series_count;
    get("experiment-note").textContent =
      `NAB · ${count} 条 AWS 监控序列。检出数按完整标注窗口计算，连续的窗外告警合为一段。延迟取已检出窗口的中位数。`;
    setMetricRows(
      get("detection-rows"),
      Object.entries(benchmark.methods).map(([key, label]) => {
        const r = benchmark[mode][key][quantile.value];
        return [
          label,
          r.detected + " / " + r.events,
          r.false_events,
          r.delay_minutes === null ? "—" : r.delay_minutes + " 分钟",
        ];
      }),
      document,
    );
  }
  scope.addEventListener("change", render);
  quantile.addEventListener("change", render);
  render();
}
