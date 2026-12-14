import { setDigits, setMetricRows } from "./showcase/digits.js";
import { withYearChange, signedPercent } from "./periods.js";
import { download } from "./export.js";
import held from "./data/cn-check.json" with { type: "json" };
import results from "./data/cn-metrics.json" with { type: "json" };

const get = (id) => document.getElementById(id);
const fmt = new Intl.NumberFormat("zh-CN");
function make(tag, text) {
  const item = document.createElement(tag);
  if (text !== undefined) item.textContent = text;
  return item;
}
function source(url) {
  const a = make("a", "年报原文");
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
      bar.setAttribute("aria-label", year + " 年浏览量");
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
  rank: "仅排名 · Huber",
  public: "多源 · Huber",
  forest: "随机森林",
  light: "LightGBM",
  xgb: "XGBoost",
  cat: "CatBoost",
  posts: "另加当年发布量 · 回顾分析",
  previous: "上年原值",
  average: "历年均值",
  lag: "历史特征 · Huber",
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
      r.median.toFixed(2) + " 倍",
      r.p90.toFixed(2) + " 倍",
      percent(r.within2),
      percent(r.mape50),
    ]),
    document,
  );
  get("cn-scope").textContent = history
    ? results.years.join("、") +
      " 年逐年回测。仅使用此前年度数据，每个目标站须有上年记录。累计样本为站点与年份组合。"
    : "2025 年 " +
      (key.startsWith("ranked")
        ? "有至少 6 个月末排名的门户"
        : "全部门户，缺失排名用榜单上限外的固定值标记") +
      "。" +
      (key.endsWith("Region") ? "逐个留出省级地区。" : "同根域名一起留出。") +
      "多源特征包括月末排名中位数、覆盖月数、CrUX 分组和行政层级。当年发布量仅用于单列的回顾分析。";
}
export function selectRecords(data, year, query) {
  const term = query.trim().toLowerCase();
  return data
    .filter(
      (r) =>
        (!year || String(r.year) === year) &&
        (r.name + r.host + r.site).toLowerCase().includes(term),
    )
    .sort((a, b) => b.year - a.year || b.pv - a.pv);
}

export function setupAnnual() {
  get("cn-count").textContent =
    results.count +
    " 条年报 · " +
    results.sites +
    " 个门户 · " +
    results.regions +
    " 个省级地区";
  get("cn-coverage").textContent =
    "固定评测样本 · 2025 年收录 " +
    results.yearCount +
    " 个门户，其中 " +
    results.matched +
    " 个有至少半年排名，" +
    results.chrome +
    " 个在 CrUX 全球前百万来源中有记录。年报覆盖不均，结果仅适用于本批政务站样本。";
  const { wins, ratioCI } = results.paired;
  get("cn-ci").textContent =
    "逐站留出时，多源 Huber 在 " +
    results.matched +
    " 个门户中有 " +
    wins +
    " 个误差更小。两种模型中位误差倍数之比（多源 ÷ 排名）的配对重抽样 95% 区间为 " +
    ratioCI.map((n) => n.toFixed(2)).join(" 至 ") +
    (ratioCI[0] <= 1 && ratioCI[1] >= 1
      ? "，仍包含 1，暂时无法确认稳定优势。"
      : "。");
  const picker = get("cn-case");
  const rows = held
    .slice()
    .sort((a, b) => a.name.localeCompare(b.name, "zh-CN"));
  for (const r of rows) picker.add(new Option(r.name, r.host));
  picker.value = "www.suzhou.gov.cn";
  function showCase() {
    const r = rows.find((v) => v.host === picker.value) ?? rows[0];
    if (!r) return;
    get("cn-case-link").href = "/lookup/" + r.host;
    get("cn-case-months").textContent = r.months + " 个月末有排名 · 2025 年 PV";
    for (const k of ["pv", "rank", "public"])
      setDigits(get("cn-demo-" + k), fmt.format(r[k]));
  }
  picker.addEventListener("change", showCase);
  showCase();
  get("cn-split").addEventListener("change", renderStudy);
  renderStudy();
  let records = null,
    offset = 0,
    busy = false;
  const search = get("cn-search"),
    year = get("cn-year"),
    size = 15;
  function render() {
    if (!records) return;
    const rows = selectRecords(records, year.value, search.value || "");
    setDigits(
      get("cn-status"),
      rows.length
        ? "第 " +
            (offset + 1) +
            "–" +
            Math.min(offset + size, rows.length) +
            " 条，共 " +
            rows.length +
            " 条"
        : "没有匹配记录，请更换年份或关键词。",
    );
    get("cn-export").disabled = !rows.length;
    get("cn-export").onclick = () =>
      download(
        [
          [
            "政府门户",
            "域名",
            "网站标识码",
            "年份",
            "年度 PV",
            "上年 PV",
            "PV 同比 (%)",
            "独立用户访问总量",
            "信息发布量",
            "年报来源",
          ],
          ...rows.map((r) => [
            r.name,
            r.host,
            r.site,
            r.year,
            r.pv,
            r.previous,
            r.change == null ? null : Number(r.change.toFixed(2)),
            r.uv,
            r.posts,
            r.url,
          ]),
        ],
        "china-portals-" + (year.value || "all"),
      );
    get("cn-back").disabled = !offset;
    get("cn-more").disabled = offset + size >= rows.length;
    get("cn-list").replaceChildren(
      ...rows.slice(offset, offset + size).map((r) => {
        const tr = make("tr"),
          head = make("td"),
          a = make("a", r.name),
          foot = make("td");
        a.href = "/lookup/" + r.host;
        head.append(a, make("small", r.host));
        foot.append(source(r.url));
        tr.append(
          head,
          ...[
            r.year,
            fmt.format(r.pv),
            signedPercent(r.change),
            fmt.format(r.uv),
            r.posts === null ? "—" : fmt.format(r.posts),
          ].map((x) => make("td", x)),
          foot,
        );
        return tr;
      }),
    );
  }
  function reset() {
    offset = 0;
    render();
  }
  async function load() {
    if (location.hash !== "#annual" || records || busy) return;
    busy = true;
    try {
      const res = await fetch("/api/annual");
      if (!res.ok) throw new Error();
      const rows = await res.json();
      if (!Array.isArray(rows)) throw new Error();
      for (const y of [...new Set(rows.map((r) => r.year))].sort(
        (a, b) => b - a,
      ))
        year.add(new Option(y + " 年", String(y)));
      records = withYearChange(rows);
      const sites = new Set(rows.map((r) => r.site));
      const regions = new Set(rows.map((r) => r.site.slice(0, 2)));
      get("cn-count").textContent =
        rows.length +
        " 条年报 · " +
        sites.size +
        " 个门户 · " +
        regions.size +
        " 个省级地区";
      showFreshness();
      render();
    } catch {
      get("cn-status").textContent = "年报加载失败，请刷新重试。";
    } finally {
      busy = false;
    }
  }
  year.addEventListener("change", reset);
  search.addEventListener("input", reset);
  get("cn-more").addEventListener("click", () => {
    offset += size;
    render();
  });
  get("cn-back").addEventListener("click", () => {
    offset = Math.max(0, offset - size);
    render();
  });
  return load;
}

async function showFreshness() {
  const label = get("cn-refresh");
  try {
    const res = await fetch("/api/updates/status");
    if (!res.ok) throw Error();
    const { annual } = await res.json();
    if (!annual.checked) {
      label.textContent = "等待首次自动检查";
      return;
    }
    const at = new Intl.DateTimeFormat("zh-CN", {
      timeZone: "Asia/Shanghai",
      dateStyle: "medium",
      timeStyle: "short",
    }).format(annual.checked);
    label.textContent = "最近检查 " + at + "（北京时间）";
    const details = ["已自动收录 " + annual.added + " 条"];
    if (annual.failed) details.push(annual.failed + " 个链接待重试");
    if (annual.review) details.push(annual.review + " 份待核实");
    get("cn-maintenance").textContent = details.join(" · ");
  } catch {
    label.textContent = "暂时无法读取自动检查时间";
  }
}
