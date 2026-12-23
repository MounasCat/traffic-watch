import { ui, locale } from "./locale.js";
import results from "./data/recovery.json" with { type: "json" };
import { setDigits } from "./showcase/digits.js";

const choices = [
  ["cn", ui("国内政务 · 全年未匹配")],
  ["fr-gap", ui("法国出版 · 仅有历史记录")],
  ["us-gap", ui("美国联邦 · 仅有历史记录")],
  ["fr-absent", ui("法国出版 · 半年未匹配")],
  ["us-absent", ui("美国联邦 · 半年未匹配")],
];
const multiple = (x) =>
  x.toLocaleString(locale, {
    maximumFractionDigits: 3,
    minimumFractionDigits: 3,
  }) + ui(" 倍");

function explanation(source, group, stats) {
  if (source === "cn")
    return (
      ui("2025 年，") +
      stats.regions +
      ui(" 个省级地区的 ") +
      stats.count +
      ui(
        " 个政府门户全年未匹配 CrUX。按地区留出，用链接中心性排名作基准，比较加入网站规模、行政层级等信息的中位数回归。",
      )
    );
  const context =
    source === "fr"
      ? ui("法国 ACPM · 2026 年 11 月单域名月报。")
      : ui(
          "美国 DAP · 2026 年 11 月 11 日至 12 月 10 日，仅统计参与主机，漏报可能造成极大偏差。",
        );
  return (
    context +
    stats.count +
    ui(" 个站") +
    (group === "gap"
      ? ui("在 6 至 10 月有记录，11 月未匹配。")
      : ui("在 6 至 11 月均未匹配。")) +
    ui("按域名五折留出，比较 Tranco 排名与结合历史热度、链接和近邻的融合模型。")
  );
}

export function setupRecovery(doc) {
  const root = doc.getElementById("recovery-study");
  if (!root) return;
  root.innerHTML = `
   <div class="reach-head">
    <h2>${ui("缺少 Chrome 数据，估算还准吗？")}</h2>
    <select id="recovery-group" aria-label="${ui("选择缺失数据评测组")}"></select>
   </div>
   <p class="recovery-context"></p>
   <div class="reach-stats">
    <div><span>${ui("仅排名 · 中位误差")}</span><strong></strong></div>
    <div><span>${ui("多源 · 中位误差")}</span><strong></strong></div>
    <div><span>${ui("多源 · 尾部误差")}</span><strong></strong></div>
    <div><span>${ui("多源 · 两倍内")}</span><strong></strong></div>
   </div>
   <p class="recovery-result" aria-live="polite"></p>
   <p class="recovery-limit"></p>`;
  const select = root.querySelector("select");
  for (const [value, label] of choices) {
    const option = doc.createElement("option");
    option.value = value;
    option.textContent = label;
    select.append(option);
  }
  function update() {
    const [source, group] = (select.value || "cn").split("-");
    const domestic = source === "cn";
    const stats = domestic ? results.cn : results[source][group];
    const base = stats.metrics.rank;
    const model = domestic ? stats.metrics.robust : stats.metrics.stack;
    const values = [
      multiple(base.median),
      multiple(model.median),
      multiple(model.p90),
      (model.within2 * 100).toFixed(1) + "%",
    ];
    root
      .querySelectorAll("strong")
      .forEach((el, i) => setDigits(el, values[i]));
    root.querySelector(".recovery-context").textContent = explanation(
      source,
      group,
      stats,
    );
    const [lo, hi] = stats.ratioCI;
    root.querySelector(".recovery-result").textContent =
      (model.median > base.median
        ? ui("多源模型的中位误差更大。")
        : ui("这组样本的多源中位误差较低。")) +
      ui("尾部误差取第 90 百分位。中位误差比的 95% 重采样区间为 ") +
      lo.toFixed(2) +
      " – " +
      hi.toFixed(2) +
      ui("。") +
      (lo <= 1 && hi >= 1 ? ui("区间包含 1，优势尚不确定。") : "");
    root.querySelector(".recovery-limit").textContent = domestic
      ? ui(
          "年报仅用于验证全年浏览量。这组结果不能用于估算高校或最近 30 天的流量。",
        )
      : (stats.count < 30 ? ui("本组样本较少。") : "") +
        ui(
          "这里按实际缺失情况分组。未匹配不代表访问量为零，结果不用于推算国内网站的浏览量。",
        );
  }
  select.addEventListener("change", update);
  update();
}
