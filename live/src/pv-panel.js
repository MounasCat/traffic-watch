import { ui, locale } from "./locale.js";
import sectors from "./data/sectors.json" with { type: "json" };
import { convertPublisher } from "./sector-report.js";
import hostModel from "./data/host-depth.json" with { type: "json" };
import { setDigits } from "./showcase/digits.js";
import model from "./data/pv-model.json" with { type: "json" };

const fmt = new Intl.NumberFormat(locale, {
  notation: "compact",
  maximumSignificantDigits: 2,
});
const compact = (v) => fmt.format(v);
const band = (r) => compact(r.lower) + " – " + compact(r.upper) + " PV";
const percent = (n) => (100 * n).toFixed(1) + "%";
const period = model.start + ui(" 至 ") + model.end;
const monthStamp = (s) => s.slice(0, 4) + "-" + s.slice(4);
const byId = (id) => document.getElementById(id);
const write = (id, value) => {
  if (id === "pv-value") setDigits(byId(id), value);
  else byId(id).textContent = value;
};

export function fromVisits(visits, depth = null, scope = "root") {
  if (
    !Number.isSafeInteger(visits) ||
    visits <= 0 ||
    (depth !== null && (!Number.isFinite(depth) || depth <= 0))
  )
    return null;
  if (depth !== null) {
    const estimate = Math.round(visits * depth);
    return Number.isSafeInteger(estimate) && estimate > 0 ? { estimate } : null;
  }
  if (scope === "gp" || scope === "pro") return convertPublisher(visits, scope);
  const single = scope === "host";
  const [min, max] = single
    ? [hostModel.min, hostModel.max]
    : [model.min[3], model.max[3]];
  if (visits < min || visits > max || !["root", "host"].includes(scope))
    return null;
  let logDepth = model.visits.weights[0],
    radius = model.visits.radius;
  if (single) {
    // Interpolate between log-scale bin centers, not across changes in scope.
    const volume = Math.log10(visits),
      knots = hostModel.logDepth;
    const x = Math.max(0, Math.min(knots.length - 1, volume - 0.5));
    const lo = Math.floor(x),
      hi = Math.ceil(x);
    logDepth = knots[lo] + (knots[hi] - knots[lo]) * (x - lo);
    radius = hostModel.radius[Math.min(knots.length - 1, Math.floor(volume))];
  }
  const logPV = Math.log(visits) + logDepth;
  return {
    estimate: Math.round(Math.exp(logPV)),
    lower: Math.max(1, Math.floor(Math.exp(logPV - radius))),
    upper: Math.ceil(Math.exp(logPV + radius)),
    depth: Math.exp(logDepth),
  };
}

export function setupPageviews() {
  const panel = byId("pv-panel"),
    visits = byId("pv-visits"),
    depth = byId("pv-depth"),
    scope = byId("pv-scope-select"),
    details = byId("pv-refine");
  write(
    "pv-method",
    period +
      ui(" · 美国 DAP 的 ") +
      model.n +
      ui(
        " 个根域名，按根域汇总参与统计的主机。5 折交叉验证中，每次留出整组域名，用训练集内部的交叉验证误差校准区间。",
      ),
  );
  write(
    "host-method",
    ui`已知同一主机的访问次数时，按访问规模平滑估算每次浏览页数。美国 DAP 的 ${hostModel.n.toLocaleString(locale)} 个主机按 ${hostModel.roots} 个根域分组留出，中位误差从统一换算的 ${hostModel.baseline.median} 倍降至 ${hostModel.local.median} 倍，参考区间覆盖率为 ${percent(hostModel.coverage)}。未验证其他行业和地区。`,
  );
  const { wins, ratio95 } = model.ensemble;
  write(
    "pv-confidence",
    ui`组合模型在 ${model.n} 个根域中有 ${wins} 个优于单月模型。中位误差倍数之比的 95% 配对重抽样区间为 ${ratio95.join(ui(" 至 "))}，仍需独立样本验证。`,
  );
  for (const [key, label] of [
    ["rank", ui("仅 Tranco 排名")],
    ["public", ui("单月多源 Huber")],
    ["ensemble", ui("三个月热度 · Huber + 极端随机树")],
    ["visits", ui("已知同期访问次数")],
  ]) {
    const m = model[key],
      tr = document.createElement("tr");
    for (const value of [
      label,
      m.median + ui(" 倍"),
      m.p90 + ui(" 倍"),
      percent(m.within2),
      percent(m.coverage),
    ]) {
      const cell = document.createElement("td");
      cell.textContent = value;
      tr.append(cell);
    }
    byId("pv-results").append(tr);
  }
  function reset() {
    visits.value = "";
    depth.value = "";
    scope.value = "root";
    details.open = false;
    byId("pv-output").hidden = true;
    write("pv-output", "");
    panel.hidden = true;
  }
  function calculate() {
    const n = Number(visits.value);
    const custom = depth.value !== "";
    const single = scope.value === "host";
    const rule = sectors.converters[scope.value];
    const r = fromVisits(n, custom ? Number(depth.value) : null, scope.value);
    byId("pv-output").hidden = false;
    if (!r) {
      const low = rule?.min ?? (single ? hostModel.min : model.min[3]);
      const high = rule?.max ?? (single ? hostModel.max : model.max[3]);
      write(
        "pv-output",
        custom
          ? ui("请输入有效的访问次数和平均浏览深度。")
          : ui("该组支持 ") +
              low.toLocaleString(locale) +
              ui(" 至 ") +
              high.toLocaleString(locale) +
              ui(" 次访问。范围外请填写实测浏览深度。"),
      );
      return;
    }
    if (custom) {
      write(
        "pv-output",
        ui("按填写的浏览深度换算为 ") +
          r.estimate.toLocaleString(locale) +
          ui(" PV。精度取决于两项输入的统计范围和准确性。"),
      );
      return;
    }
    const label = rule
      ? scope.value === "gp"
        ? ui("法国大众网站")
        : ui("法国专业网站")
      : single
        ? ui("美国单主机")
        : ui("美国根域");
    const info = sectors.methods[scope.value];
    const detail = rule
      ? " " +
        info.n +
        ui(" 站留出回测中，") +
        info.methods.local.covered +
        ui(" 站实测值落入区间。") +
        (rule.calibration < 20 ? ui("校准样本少，区间不稳定。") : "")
      : "";
    write(
      "pv-output",
      ui("约 ") +
        compact(r.estimate) +
        ui(" PV · 参考区间 ") +
        band(r) +
        ui("。按") +
        label +
        ui("样本每次访问约 ") +
        r.depth.toFixed(2) +
        ui(" 页估算，未计入访问次数本身的误差。") +
        detail,
    );
  }
  byId("pv-form").addEventListener("submit", (event) => {
    event.preventDefault();
    calculate();
  });
  for (const el of [visits, depth, scope])
    el.addEventListener("input", () => {
      byId("pv-output").hidden = true;
    });
  function show(reports) {
    panel.hidden = reports.some(
      (r) =>
        r.metric === "audited-month" ||
        r.metric === "annual-pv" ||
        r.metric === "annual-estimate" ||
        r.metric === "counter-days" ||
        r.metric === "campus-annual" ||
        r.metric === "disclosure" ||
        r.metric === "pageviews" ||
        r.source === "美国 DAP",
    );
    if (panel.hidden) return;
    const r = reports.find((r) => r.pvReference)?.pvReference;
    byId("pv-summary").hidden = !r;
    write(
      "pv-action",
      r
        ? ui("用访问次数换算浏览量")
        : ui("公开信号不足，可用访问次数换算浏览量"),
    );
    if (!r) return;
    const peer = r.kind === "peers";
    write(
      "pv-kicker",
      peer
        ? ui("相近排名网站 · 30 天浏览量")
        : ui("30 天浏览量估算 · 低置信度"),
    );
    write("pv-value", peer ? band(r) : ui("约 ") + compact(r.estimate) + " PV");
    write(
      "pv-range",
      peer ? ui("美国 DAP 样本的中间 50%") : ui("参考区间 ") + band(r),
    );
    write(
      "pv-scope",
      peer
        ? ui("以 ") + r.root + ui(" 的排名匹配")
        : r.root + ui(" · 根域及子域"),
    );
    write(
      "pv-detail",
      peer
        ? ui("公开信号不全，暂不估算目标网站。这里列出与该域排名接近的 ") +
            r.count +
            ui(" 个美国联邦网站的实测分布。")
        : ui("仅供判断量级。美国联邦网站样本中，约 ") +
            percent(model.ensemble.coverage) +
            ui(" 的实测值落入区间。其他地区和行业的误差未知。"),
    );
    write(
      "pv-data",
      period +
        ui(" · Tranco 快照 #") +
        r.rank.toLocaleString(locale) +
        (peer
          ? ui(" · 美国 DAP")
          : " · CrUX " +
            monthStamp(model.months[0]) +
            ui(" 至 ") +
            monthStamp(model.months.at(-1)) +
            ui(" · 最近一月 ") +
            r.originCount +
            ui(" 个来源")),
    );
  }
  return { show, reset };
}
