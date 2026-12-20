// Historical experiment only. No estimate from this view enters live lookup results.
import study from "./data/transfer.json" with { type: "json" };
import { add, choices, link } from "./study-controls.js";
import { setDigits } from "./showcase/digits.js";

const times = (value) => value.toFixed(3) + " 倍";
const number = (value) => value.toLocaleString("zh-CN");
const methods = [
  ["base", "无同城参考"],
  ["transfer1", "1 份年报 · 学习权重"],
  ["transfer2", "2 份年报 · 学习权重"],
  ["transfer3", "3 份年报 · 学习权重"],
  ["blend", "3 份年报 · 固定权重"],
];

export function setupTransfer(doc) {
  const root = doc.getElementById("transfer-study");
  const rows = study.rows.filter((r) => r.peers.length === 3);
  const header = add(root, "div", null, "reach-head");
  add(header, "h2", "同城年报能帮多少忙？");
  const method = choices(header, "选择同城参考数量和校准方法", methods);
  method.id = "transfer-method";
  method.value = "transfer2";
  add(
    root,
    "p",
    `用 ${study.year} 年同一批 ${rows.length} 个区县政府网站做回测。先用外省网站训练模型，再逐份加入同城其他区县的年报。目标站的浏览量只用于核对结果。`,
  );
  const stats = add(root, "div", null, "reach-stats");
  const cells = ["中位误差", "P90 误差", "误差在两倍内", "胜过无参考"].map(
    (title) => {
      const item = add(stats, "div");
      add(item, "span", title);
      return add(item, "strong");
    },
  );
  const context = add(root, "p");
  const line = add(root, "div", null, "reach-head");
  add(line, "h3", "核对单站全年浏览量");
  const target = choices(
    line,
    "选择回测网站",
    rows.map((r) => [r.series_id, study.sites[r.series_id].name]),
  );
  target.id = "transfer-target";
  const example = add(root, "p");
  example.setAttribute("aria-live", "polite");
  const links = add(root, "div", null, "claim-links");
  function showSite() {
    const row = rows.find((r) => r.series_id === target.value);
    const key = method.value;
    const count = key === "base" ? 0 : key === "blend" ? 3 : Number(key.at(-1));
    const estimate = row[key];
    example.textContent = `${row.series_id} · 估算 ${number(estimate)} PV，年报披露 ${number(row.pv)} PV，误差 ${times(Math.max(estimate / row.pv, row.pv / estimate))}。`;
    links.replaceChildren();
    link(links, { kind: "目标站年报", url: study.sites[row.series_id].url });
    for (const host of row.peers.slice(0, count)) {
      const site = study.sites[host];
      link(links, { kind: site.name, url: site.url });
    }
  }
  function update() {
    const key = method.value;
    const metric = study.methods[key];
    const error = (r, k) => Math.abs(Math.log(r[k] / r.pv));
    const wins = rows.filter((r) => error(r, key) < error(r, "base")).length;
    [
      times(metric.median),
      times(metric.p90),
      (100 * metric.within2).toFixed(1) + "%",
      key === "base" ? "对照组" : wins + " / " + rows.length,
    ].forEach((v, i) => setDigits(cells[i], v));
    const reduced = study.withoutLargest[key];
    context.textContent = `误差倍数越接近 1 越好。样本覆盖 ${study.paired.regions} 个省级地区，其中 ${study.provinces[study.largest]} 站来自云南。剔除云南后，另 ${reduced.n} 站的中位误差为 ${times(reduced.median)}。样本有限，不能据此推断高校或近 30 天流量。`;
    showSite();
  }
  target.addEventListener("change", showSite);
  method.addEventListener("change", update);
  update();
}
