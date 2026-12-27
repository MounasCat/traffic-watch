import { months, score } from "./model.js";

export const words = (en) => (english, chinese) => (en ? english : chinese);
// Reuse formatters while the slider is moving.
const number = new Intl.NumberFormat("en-US");
const shortMonth = new Intl.DateTimeFormat("en-US", {
  year: "numeric",
  month: "short",
  timeZone: "UTC",
});
export const pv = (x) => number.format(x);
export const fullMonth = (en, index) => {
  const [year, month] = months[index].split("-").map(Number);
  return en
    ? shortMonth.format(Date.UTC(year, month - 1))
    : year + " 年 " + month + " 月";
};

export function status(en, row) {
  const t = words(en);
  if (row.hit === null) return t("Missing", "缺测");
  if (row.estimate === row.actual) return t("Exact", "相同");
  return row.estimate > row.actual ? t("High", "高估") : t("Low", "低估");
}

// Near the threshold a rounded '1.80' can represent either outcome.
// Display extra precision or an inequality, while scoring integers only.
export function factor(row) {
  if (row.factor === null) return "—";
  if (
    5 * Math.max(row.estimate, row.actual) ===
    9 * Math.min(row.estimate, row.actual)
  )
    return "1.80×";
  if (row.factor.toFixed(2) !== "1.80") return row.factor.toFixed(2) + "×";
  if (row.factor.toFixed(4) !== "1.8000") return row.factor.toFixed(4) + "×";
  if (row.factor.toFixed(6) !== "1.800000") return row.factor.toFixed(6) + "×";
  return row.hit ? "< 1.80×" : "> 1.80×";
}

function badge(en, row) {
  const t = words(en);
  if (row.hit === null) return t("Missing", "缺测");
  return row.hit ? t("Hit", "达标") : t("Miss", "未达标");
}

function summary(en, row, index) {
  const t = words(en);
  return [
    fullMonth(en, index),
    t("Estimate ", "估计 ") + pv(row.estimate),
    row.actual === null
      ? t("No report", "缺少月报")
      : t("Report ", "实测 ") +
        pv(row.actual) +
        " · " +
        factor(row) +
        " · " +
        badge(en, row),
  ].join(" · ");
}

export function detail(en, row, index) {
  const t = words(en);
  const desc =
    row.actual === null
      ? t("Unscored", "不计分")
      : status(en, row) + " · " + badge(en, row);
  return `<div class="focusMonth"><b>${fullMonth(en, index)}</b><span>${row.days} ${t("days", "天")}</span></div>
    <div><span>${t("Reported PV", "实测 PV")}</span><b>${row.actual === null ? "—" : pv(row.actual)}</b></div>
    <div><span>${t("Estimate", "当月估值")}</span><b>${pv(row.estimate)}</b></div>
    <div><span>${desc}</span><b class="${row.hit === true ? "success" : ""}">${factor(row)}</b></div>`;
}

function topTick(high) {
  const unit = 10 ** Math.max(0, Math.floor(Math.log10(high)) - 1);
  return Math.ceil(high / (4 * unit)) * 4 * unit;
}

// The bar values are raw monthly PV. The line moves slightly because
// a fixed daily rate produces different totals for 28, 30 or 31 days.
export function chart(en, rows) {
  const top = topTick(
    Math.max(...rows.flatMap((r) => [r.estimate, r.actual ?? 0])),
  );
  const y = (pv) => Number((240 * (1 - pv / top)).toFixed(3));
  const gaps = [];
  const bars = rows
    .map((r, i) => {
      const x = i * 50 + 10;
      if (r.actual === null) {
        gaps.push(
          `<g transform="translate(${x + 15} 226)"><rect x="-13" y="-10" width="26" height="20" class="gap-paper" rx="6"/><path class="gap" d="M-7 -5l14 10m-14 0l14-10"/></g>`,
        );
        return "";
      }
      const height = Math.max(0.35, 240 - y(r.actual));
      return `<rect class="${r.hit ? "made" : "actual"}" x="${x}" y="${240 - height}" width="30" height="${height}" rx="${Math.min(4, height / 2)}"/>`;
    })
    .join("");
  const line = rows
    .map((r, i) => `${i ? "V" : "M0 "}${y(r.estimate)}H${50 * (i + 1)}`)
    .join("");
  const ticks = [4, 3, 2, 1, 0]
    .map((n) => `<span>${pv((n * top) / 4)}</span>`)
    .join("");
  return {
    axis: ticks,
    shapes: `<path class="grid" d="M0 0H650M0 60H650M0 120H650M0 180H650M0 240H650"/>${bars}<path class="estimate" d="${line}"/>${gaps.join("")}`,
    labels: rows.map((r, i) => summary(en, r, i)),
  };
}

export function tableRows(en, rows) {
  return rows
    .map(
      (r, i) => `<tr><th scope="row">${months[i]}</th>
    <td>${r.actual === null ? "—" : pv(r.actual)}</td><td>${pv(r.estimate)}</td>
    <td>${factor(r)}</td><td class="${r.hit ? "success" : ""}">${badge(en, r)}</td></tr>`,
    )
    .join("");
}

export function breakdown(en, site, point) {
  const result = score(site, point);
  const t = words(en);
  const kind = site.transfer
    ? t("Transfer site", "迁移组")
    : t("Development site", "开发组");
  return {
    ...result,
    kind: kind + (site.filing ? t(" · ICP shown", " · 首页有备案标记") : ""),
    summary: t(
      `${result.hits} of ${result.count} months below 1.8×`,
      `${result.count} 个月中有 ${result.hits} 个月低于 1.8 倍`,
    ),
    graphic: chart(en, result.rows),
    body: tableRows(en, result.rows),
  };
}
