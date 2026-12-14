import { setDigits } from "./showcase/digits.js";
import model from "./data/pv-model.json" with { type: "json" };

const fmt = new Intl.NumberFormat("zh-CN", {
  notation: "compact",
  maximumSignificantDigits: 2,
});
const compact = (v) => fmt.format(v);
const band = (r) => compact(r.lower) + " – " + compact(r.upper) + " PV";
const percent = (n) => (100 * n).toFixed(1) + "%";
const period = model.start + " 至 " + model.end;
const byId = (id) => document.getElementById(id);
const write = (id, value) => {
  if (id === "pv-value") setDigits(byId(id), value);
  else byId(id).textContent = value;
};

export function fromVisits(visits, depth = null) {
  if (
    !Number.isSafeInteger(visits) ||
    visits <= 0 ||
    (depth !== null && (!Number.isFinite(depth) || depth <= 0))
  )
    return null;
  const logPV = Math.log(visits) + model.visits.weights[0];
  const estimate = Math.round(
    depth === null ? Math.exp(logPV) : visits * depth,
  );
  if (!Number.isSafeInteger(estimate) || estimate < 1) return null;
  if (depth !== null) return { estimate };
  if (visits < model.min[3] || visits > model.max[3]) return null;
  const upper = Math.ceil(Math.exp(logPV + model.visits.radius));
  const lower = Math.floor(Math.exp(logPV - model.visits.radius));
  return { estimate, lower, upper };
}

export function setupPageviews() {
  const panel = byId("pv-panel"),
    visits = byId("pv-visits"),
    depth = byId("pv-depth"),
    details = byId("pv-refine");
  write(
    "pv-method",
    period +
      " · 美国 DAP 的 " +
      model.n +
      " 个根域名，按根域汇总参与统计的主机。5 折交叉验证中，每次留出整组域名，用训练集内部的交叉验证误差校准区间。",
  );
  for (const [key, label] of [
    ["rank", "仅 Tranco 排名"],
    ["public", "排名、外链和 Chrome 热度"],
    ["visits", "已知同期访问次数"],
  ]) {
    const m = model[key],
      tr = document.createElement("tr");
    for (const value of [
      label,
      m.median + " 倍",
      m.p90 + " 倍",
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
    details.open = false;
    byId("pv-output").hidden = true;
    write("pv-output", "");
    panel.hidden = true;
  }
  function calculate() {
    const n = Number(visits.value);
    const custom = depth.value !== "";
    const r = fromVisits(n, custom ? Number(depth.value) : null);
    byId("pv-output").hidden = false;
    write(
      "pv-output",
      !r
        ? "请检查输入。未填写浏览深度时，访问次数需在 " +
            model.min[3] +
            " 到 " +
            model.max[3].toLocaleString("zh-CN") +
            " 之间。"
        : custom
          ? "按填写的浏览深度换算为 " +
            r.estimate.toLocaleString("zh-CN") +
            " PV。精度取决于两项输入的统计范围和准确性。"
          : "约 " +
            compact(r.estimate) +
            " PV · 参考区间 " +
            band(r) +
            "。按美国样本每次访问约 " +
            Math.exp(model.visits.weights[0]).toFixed(2) +
            " 页估算，未计入访问次数本身的误差。",
    );
  }
  byId("pv-form").addEventListener("submit", (event) => {
    event.preventDefault();
    calculate();
  });
  for (const el of [visits, depth])
    el.addEventListener("input", () => {
      byId("pv-output").hidden = true;
    });
  function show(reports) {
    panel.hidden = reports.some(
      (r) =>
        r.metric === "annual-pv" ||
        r.metric === "pageviews" ||
        r.source === "美国 DAP",
    );
    if (panel.hidden) return;
    const r = reports.find((r) => r.pvReference)?.pvReference;
    byId("pv-summary").hidden = !r;
    write(
      "pv-action",
      r ? "用访问次数换算浏览量" : "公开信号不足，可用访问次数换算浏览量",
    );
    if (!r) return;
    const peer = r.kind === "peers";
    write(
      "pv-kicker",
      peer ? "相近排名网站 · 30 天浏览量" : "30 天浏览量估算 · 低置信度",
    );
    write("pv-value", peer ? band(r) : "约 " + compact(r.estimate) + " PV");
    write("pv-range", peer ? "美国 DAP 样本的中间 50%" : "参考区间 " + band(r));
    write(
      "pv-scope",
      peer ? "以 " + r.root + " 的排名匹配" : r.root + " · 根域及子域",
    );
    write(
      "pv-detail",
      peer
        ? "公开信号不全，暂不估算目标网站。这里列出与该域排名接近的 " +
            r.count +
            " 个美国联邦网站的实测分布。"
        : "仅供判断量级。美国联邦网站样本中，约 " +
            percent(model.public.coverage) +
            " 的实测值落入区间。其他地区和行业的误差未知。",
    );
    write(
      "pv-data",
      period +
        " · Tranco 快照 #" +
        r.rank.toLocaleString("zh-CN") +
        (peer
          ? " · 美国 DAP"
          : " · Majestic 引用子网 " +
            r.subnets.toLocaleString("zh-CN") +
            " · CrUX " +
            model.month.slice(0, 4) +
            "-" +
            model.month.slice(4)),
    );
  }
  return { show, reset };
}
