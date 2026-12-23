import { reportLink as lookupLink } from "./dashboard-links.js";
import { english, ui, locale } from "./locale.js";
import { setDigits, setMetricRows } from "./showcase/digits.js";
import { withYearChange, signedPercent } from "./periods.js";
import { setupDirectory } from "./cn-directory.js";
export { showCampus, selectRecords } from "./cn-directory.js";
import held from "./data/cn-check.json" with { type: "json" };
import results from "./data/cn-metrics.json" with { type: "json" };

const get = (id) => document.getElementById(id);
const fmt = new Intl.NumberFormat(locale);
function make(tag, text) {
  const item = document.createElement(tag);
  if (text !== undefined) item.textContent = text;
  return item;
}
function source(url) {
  const a = make("a", ui("年报原文"));
  a.href = url;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  return a;
}
export function showYears(years = []) {
  get("cn-years").hidden = !years.length;
  if (!years.length) return;
  const max = Math.max(...years.map((row) => row[1]));
  const changes = withYearChange(
    years.map(([year, pv, , , , site]) => ({ year, pv, site })),
  );
  get("cn-series").replaceChildren(
    ...years.map(([year, pv, , , url], index) => {
      const row = make("div"),
        bar = make("meter");
      bar.min = 0;
      bar.max = max;
      bar.value = pv;
      bar.setAttribute("aria-label", year + ui(" 年浏览量"));
      row.append(
        make("span", year),
        bar,
        make("strong", fmt.format(pv)),
        make("small", signedPercent(changes[index].change)),
        source(url),
      );
      return row;
    }),
  );
}

const names = {
  rank: ui("仅排名 · Huber"),
  public: ui("多源 · Huber"),
  forest: ui("随机森林"),
  hist: ui("直方图梯度提升"),
  xgb: "XGBoost",
  cat: "CatBoost",
  posts: ui("另加当年发布量 · 回顾分析"),
  levelRidge: ui("仅层级岭回归"),
  sameLevel: ui("同层级部门中位数"),
  segmented: ui("分行业岭回归"),
  transfer: ui("加入门户样本 · 迁移学习"),
  trend: ui("历史增长率中位数"),
  shared: ui("跨类别增长率 · Huber"),
  previous: ui("上年原值"),
  average: ui("历年均值"),
  lag: ui("历史特征 · Huber"),
};
const percent = (n) => (100 * n).toFixed(1) + "%";
export function renderStudy() {
  const key = get("cn-split").value || "rankedSite";
  const stats = results[key];
  if (!stats) return;
  const history = key === "history";
  get("cn-paired").hidden = key !== "rankedSite";
  setMetricRows(
    get("cn-rows"),
    Object.entries(stats).map(([model, r]) => [
      names[model],
      r.n,
      r.median.toFixed(2) + ui(" 倍"),
      r.p90.toFixed(2) + ui(" 倍"),
      percent(r.within2),
      percent(r.mape50),
    ]),
    document,
  );
  const cold = key.startsWith("cold");
  const forward = key.startsWith("forward");
  get("cn-coverage").hidden = cold || forward;
  if (cold || forward) {
    get("cn-scope").textContent =
      key.slice(-4) +
      (cold
        ? ui(
            " 年部门网站。逐个留出省级地区，训练只用此前年度的外地网站。模型仅知道目标站的行政层级与类别，未使用该站流量。",
          )
        : ui(
            " 年政务网站。仅比较连续两年标识码和域名一致的站点，模型只用往年数据。",
          ));
    const checked = results.regionChecks?.[key];
    const model = cold ? "segmented" : "shared";
    const limits = checked?.ratioCI?.[model];
    if (limits)
      get("cn-scope").textContent +=
        ui("按 ") +
        checked.regions +
        ui(" 个地区整组重抽样，") +
        names[model] +
        ui("相对") +
        names[checked.baseline] +
        ui("的中位误差倍数之比，95% 区间为 ") +
        limits.map((n) => n.toFixed(2)).join(ui(" 至 ")) +
        (limits[0] <= 1 && limits[1] >= 1
          ? ui("，尚不能确认稳定改善。")
          : ui("。"));
    return;
  }
  get("cn-scope").textContent = history
    ? results.years.join(ui("、")) +
      ui(
        " 年逐年回测。仅使用此前年度数据，每个目标站须有上年记录。累计样本为站点与年份组合。",
      )
    : ui("2025 年 ") +
      (key.startsWith("ranked")
        ? ui("有至少 6 个月末排名的门户")
        : ui("全部门户，缺失排名用榜单上限外的固定值标记")) +
      ui("。") +
      (key.endsWith("Region")
        ? ui("逐个留出省级地区。")
        : ui("同根域名一起留出。")) +
      ui(
        "多源特征包括月末排名中位数、覆盖月数、CrUX 分组和行政层级。当年发布量仅用于单列的回顾分析。",
      );
}
export function setupAnnual() {
  get("cn-count").textContent =
    results.count +
    ui(" 条年报 · ") +
    results.sites +
    ui(" 个网站 · ") +
    results.regions +
    ui(" 个省级地区");
  get("cn-coverage").textContent =
    ui("固定评测样本 · 2025 年收录 ") +
    results.yearCount +
    ui(" 个门户，其中 ") +
    results.matched +
    ui(" 个有至少半年排名，") +
    results.chrome +
    ui(
      " 个在 CrUX 全球前百万来源中有记录。年报覆盖不均，结果仅适用于本批政务站样本。",
    );
  const { wins, ratioCI } = results.paired;
  get("cn-ci").textContent =
    ui("逐站留出时，多源 Huber 在 ") +
    results.matched +
    ui(" 个门户中有 ") +
    wins +
    ui(
      " 个误差更小。两种模型中位误差倍数之比（多源 ÷ 排名）的配对重抽样 95% 区间为 ",
    ) +
    ratioCI.map((n) => n.toFixed(2)).join(ui(" 至 ")) +
    (ratioCI[0] <= 1 && ratioCI[1] >= 1
      ? ui("，仍包含 1，暂时无法确认稳定优势。")
      : ui("。"));
  const picker = get("cn-case");
  const rows = held
    .slice()
    .sort((a, b) =>
      english
        ? a.host.localeCompare(b.host, locale)
        : a.name.localeCompare(b.name, "zh-CN"),
    );
  for (const r of rows)
    picker.add(new Option(english ? r.host : r.name, r.host));
  picker.value = "www.suzhou.gov.cn";
  function showCase() {
    const r = rows.find((v) => v.host === picker.value) ?? rows[0];
    if (!r) return;
    get("cn-case-link").href = lookupLink(r.host);
    get("cn-case-months").textContent =
      r.months + ui(" 个月末有排名 · 2025 年 PV");
    for (const k of ["pv", "rank", "public"])
      setDigits(get("cn-demo-" + k), fmt.format(r[k]));
  }
  picker.addEventListener("change", showCase);
  showCase();
  get("cn-split").addEventListener("change", renderStudy);
  renderStudy();
  return setupDirectory();
}
