import { english, ui, locale } from "./locale.js";
import sector from "./data/sectors.json" with { type: "json" };
import { setDigits } from "./showcase/digits.js";
const fmt = new Intl.NumberFormat(locale);
const pct = (n) => (100 * n).toFixed(1) + "%";
const techniques = {
  median: ui("中位深度"),
  trend: ui("访问规模回归"),
  bands: ui("分档深度"),
  ridge: ui("岭回归"),
  trees: ui("极端随机树"),
  blend: ui("组合模型"),
};

export function setupSectorStudy(doc) {
  const get = (id) => doc.getElementById("sector-" + id);
  const scope = get("scope");
  const site = get("site");
  const records = [...sector.published].sort((a, b) =>
    a.name.localeCompare(b.name, "fr"),
  );
  site.replaceChildren(
    ...records.map((row, i) => new Option(row.name, String(i))),
  );
  site.value = String(
    Math.max(
      0,
      records.findIndex((r) => r.name.toLowerCase() === "lemonde.fr"),
    ),
  );
  function showPublisher() {
    const r = records[Number(site.value)];
    setDigits(get("pv"), fmt.format(r.pv));
    setDigits(get("visits"), fmt.format(r.visits));
    get("source").href = "https://www.acpm.fr" + r.path;
    get("domain").textContent =
      (r.domains.length === 1
        ? ui("单域名 · ")
        : ui("品牌合计 · ") + r.domains.length + ui(" 个域名，不可拆分 · ")) +
      r.domains.join(ui("、"));
    const list = get("predictions");
    list.replaceChildren();
    for (const [key, label] of [
      ["blind", ui("仅用公开信号")],
      ["known", ui("已知访问次数")],
    ]) {
      if (!r[key]) continue;
      const [pv, lo, hi] = r[key];
      const line = doc.createElement("p");
      line.textContent = label + ui(" · 留出估算 ") + fmt.format(pv) + " PV";
      const range = doc.createElement("small");
      range.textContent =
        ui("参考区间 ") + fmt.format(lo) + " – " + fmt.format(hi) + " PV";
      list.append(line, range);
    }
    if (!r.known)
      list.textContent = ui("该品牌与其他品牌共用域名，未纳入留出评测。");
  }
  function render() {
    const key = scope.value;
    const r = sector.methods[key];
    const cold = key === "public";
    const isFrench = cold || key === "gp" || key === "pro";
    get("period").textContent =
      (isFrench
        ? ui("ACPM · 2026 年 11 月")
        : ui("TOPlist · 2026 年 12 月 17 日采集时的当日累计")) +
      " · " +
      r.n +
      ui(" 个留出样本");
    get("task").textContent = cold
      ? ui(
          "只用 Chrome 榜单与链接网络估算月度 PV。仅纳入能匹配两类信号的单域名品牌，不使用访问次数。",
        )
      : ui("已知同期访问次数，按每次访问的浏览页数估算 PV。") +
        (isFrench
          ? ui("按品牌统计范围核对。")
          : ui(
              "仅做日内压力测试。捷克榜单中部分访问数低于美国模型的 10 次下限，不外推到整日或整月。",
            ));
    get("control").textContent = cold ? ui("美国样本训练") : ui("美国样本换算");
    get("adapted").textContent = cold ? ui("法国样本训练") : ui("同类网站训练");
    for (const [key, m] of Object.entries(r.methods)) {
      setDigits(get(key + "-median"), m.median.toFixed(3) + "×");
      setDigits(get(key + "-p90"), m.p90.toFixed(3) + "×");
      setDigits(get(key + "-within"), pct(m.within2));
      setDigits(get(key + "-width"), m.radiusFactor.toFixed(2) + "×");
      setDigits(get(key + "-coverage"), pct(m.covered / r.n));
      get(key + "-bar").style.setProperty("--fill", String(m.within2));
    }
    const wins = {};
    for (const f of r.folds) wins[f.method] = (wins[f.method] ?? 0) + 1;
    const local = r.methods.local;
    get("explain").textContent =
      ui("五折内分别选模 · ") +
      Object.entries(wins)
        .map(([k, n]) => techniques[k] + " " + n + (english ? "×" : " 次"))
        .join(ui("，")) +
      ui("。同类模型的参考区间覆盖 ") +
      local.covered +
      " / " +
      r.n +
      ui(" 个实测值。") +
      (r.folds.some((f) => f.calibration < 20)
        ? ui("校准样本较少，覆盖率容易波动。")
        : ui("目标覆盖率为 90%，不保证单站精度。"));
    get("scope-source").href = cold
      ? "https://www.acpm.fr/page/la-frequentation-des-sites-applications"
      : isFrench
        ? "https://www.acpm.fr/classements/united-web-sites-" +
          (key === "pro" ? "pro" : "gp")
        : "https://www.toplist.cz/";
  }
  scope.addEventListener("change", render);
  site.addEventListener("change", showPublisher);
  render();
  showPublisher();
}
