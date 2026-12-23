import { download } from "./export.js";
import { evidenceFor } from "./disclosures.js";
import { reportTerm } from "./report-copy.js";
import { historyRows } from "./history-export.js";
import { locale, ui } from "./locale.js";

const number = new Intl.NumberFormat(locale);
const pct = new Intl.NumberFormat(locale, {
  style: "percent",
  maximumFractionDigits: 1,
  signDisplay: "exceptZero",
});
const amount = (r) => (r.approximate ? "≈" : "") + number.format(r.value);
const indexOfMonth = (month) =>
  Number(month.slice(0, 4)) * 12 + Number(month.slice(5)) - 1;
const monthOfIndex = (i) =>
  Math.floor(i / 12) + "-" + String((i % 12) + 1).padStart(2, "0");

// Work in calendar months. A gap must not shift a bar or turn the last
// available observation into a month-over-month or year-over-year comparison.
export function historyWindow(rows, month) {
  const byMonth = new Map(rows.map((r) => [r.month, r]));
  const last = indexOfMonth(rows.at(-1).month);
  const index = indexOfMonth(month);
  const end = last - Math.floor((last - index) / 12) * 12;
  const start = Math.max(indexOfMonth(rows[0].month), end - 11);
  const slots = Array.from({ length: end - start + 1 }, (_, i) => {
    const key = monthOfIndex(start + i);
    return { month: key, row: byMonth.get(key) };
  });
  const current = byMonth.get(month);
  function compare(offset) {
    const key = monthOfIndex(index - offset);
    const row = byMonth.get(key);
    return {
      month: key,
      row,
      change: row?.value ? (current.value - row.value) / row.value : null,
    };
  }
  return { slots, current, lastMonth: compare(1), lastYear: compare(12) };
}

function scopeLabel(data) {
  const hosts = data.hosts.join(", ");
  switch (data.scope) {
    case "host-set":
      return ui`合计范围 · ${hosts}`;
    case "host": {
      const rows = evidenceFor(new URL(data.url));
      const note = rows.find((r) => r.scopeNote)?.scopeNote;
      const scope = ui`单一主机 · ${hosts}`;
      if (note) return scope + " · " + reportTerm(note);
      if (rows[0]?.scope.includes("高校"))
        return scope + " · " + ui("学生运营的独立网站，不能代表学校官网。");
      return scope;
    }
    case "web-application":
      return ui`网页应用 · ${hosts}。UTC 自然月，未按主机筛选。`;
    case "counter-project":
      return ui`Statcounter 项目 · ${hosts}。可能跨域，时区未注明。月值取自逐日合计，零值日无法排除统计中断。`;
    case "publisher-property":
      if (data.source === "Fangtuo")
        return ui`方拓工作室 · ${hosts}。UTC+8，仅计已安装脚本的页面，未按主机筛选。`;
      if (data.source === "Plausible")
        return ui`Plausible 站点 · ${hosts}。UTC+8，未导入其他来源，未按主机筛选。`;
      return ui`百度统计网站 · ${hosts}。2023 年月表与逐日合计一致，时区和主机筛选条件未公布。`;
    case "publisher-host":
      return ui`按主机统计的 GA4 浏览量 · ${hosts}。发布方未公布统计时区或逐日明细。`;
    case "cloudflare-rum-site":
      return ui`浏览器计数 · ${hosts}。按 UTC 汇总，可能抽样或跨主机。不含地区未知的记录，仅覆盖安装脚本的页面。`;
    case "edge-zone":
      return ui`Cloudflare 区域 · ${hosts}。UTC 自然月，可能包括其他主机和机器人。`;
    case "publisher-site":
      return ui`站主披露 · ${hosts}。统计时区、每日覆盖和主机范围未核实。`;
    case "government-portal":
      return ui`发布方界定的门户 · ${hosts}。原始资料未注明时区。`;
    case "project":
      return ui`维基项目 · ${hosts} · 仅用户浏览量`;
    case "historical-domain":
      return ui`历史披露 · ${hosts}。域名运营方可能已变更。`;
    case "publisher-domain":
      return ui`出版网站 · ${hosts}`;
  }
}

function growth(current, { row, change }) {
  if (change === null) return "—";
  const prefix = current.approximate || row.approximate ? "≈" : "";
  // A real but very small change must not look like a flat month.
  if (change !== 0 && Math.abs(change) < 0.001)
    return prefix + (change > 0 ? "↑" : "↓") + " <0.1%";
  return prefix + pct.format(change);
}

export function setupHistory(doc, save = download) {
  const get = (id) => doc.getElementById(id);
  const panel = get("month-history");
  const picker = get("history-month");
  const bars = get("history-bars");
  const older = get("history-older");
  const newer = get("history-newer");
  const source = get("history-source");
  let data;
  let position;

  function comparison(current, base, rateId, recordId) {
    const { month, row } = base;
    const rate = get(rateId);
    rate.textContent = growth(current, base);
    get(recordId).textContent =
      month +
      " · " +
      (!row
        ? ui("无记录")
        : row.value === 0
          ? ui("基期为零")
          : amount(row) + " PV");
  }

  function draw(slots) {
    const peak = slots.reduce(
      (best, { row }) =>
        row && (!best || row.value > best.value) ? row : best,
      null,
    );
    const max = peak.value;
    get("history-max").textContent = ui`最高 ${amount(peak)} PV`;
    get("history-window").textContent = [
      slots[0].month,
      slots.at(-1).month,
    ].join(" – ");
    get("history-gap").hidden = slots.every(({ row }) => row);
    bars.replaceChildren(
      ...slots.map(({ row, month }) => {
        const bar = doc.createElement("button");
        bar.type = "button";
        bar.dataset.month = month;
        bar.title =
          month + " · " + (row ? amount(row) + " PV" : ui("没有该月记录"));
        bar.setAttribute("aria-label", bar.title);
        const fill = doc.createElement("i");
        fill.setAttribute("aria-hidden", "true");
        if (row) {
          fill.style.height = (max ? (100 * row.value) / max : 0) + "%";
          if (row.value === 0) bar.dataset.zero = "";
          bar.addEventListener("click", () => choose(data.months.indexOf(row)));
        } else bar.disabled = true;
        const label = doc.createElement("span");
        label.textContent = month.slice(5);
        bar.append(fill, label);
        return bar;
      }),
    );
  }

  function choose(index) {
    const row = data?.months[index];
    if (!row) return;
    position = index;
    picker.value = row.month;
    older.disabled = index === 0;
    newer.disabled = index === data.months.length - 1;
    get("history-stamp").textContent = row.month;
    get("history-value").textContent = amount(row);
    source.href = row.sourceUrl;
    if (data.scope === "counter-project") {
      const [year, month] = row.month.split("-").map(Number);
      const days = new Date(Date.UTC(year, month, 0)).getUTCDate();
      get("history-scope").textContent =
        scopeLabel(data) +
        " " +
        ui`当月 ${days} 天中，${row.positiveDays} 天有正值。`;
    }

    if (data.months.length === 1) return;
    const { slots, lastMonth, lastYear } = historyWindow(
      data.months,
      row.month,
    );
    comparison(row, lastMonth, "history-mom", "history-last");
    comparison(row, lastYear, "history-yoy", "history-year");
    // Preserve keyboard focus when the selected bar stays on the same page.
    if (bars.firstElementChild?.dataset.month !== slots[0].month) draw(slots);
    for (const button of bars.children)
      if (!button.disabled)
        button.setAttribute(
          "aria-pressed",
          String(button.dataset.month === row.month),
        );
  }

  function reset() {
    data = null;
    panel.hidden = true;
    bars.replaceChildren();
    picker.replaceChildren();
    source.removeAttribute("href");
    for (const id of [
      "value",
      "stamp",
      "scope",
      "period",
      "only",
      "window",
      "max",
      "year",
      "last",
      "mom",
      "yoy",
    ])
      get("history-" + id).textContent = "";
  }

  function show(series) {
    if (series === data) return;
    if (series?.status !== "measured" || !series.months.length) return reset();
    const selected = data?.url === series.url ? picker.value : null;
    data = series;
    const { months, timeZone } = series;
    const single = months.length === 1;
    const zone = timeZone === "Asia/Shanghai" ? ui("北京时间") : timeZone;
    get("history-period").textContent = [
      data.source,
      zone,
      !single &&
        (data.scope === "counter-project"
          ? ui`${months.length} 个月有记录`
          : ui`${months.length} 个完整月份`),
      !single && months[0].month + " – " + months.at(-1).month,
    ]
      .filter(Boolean)
      .join(" · ");
    const detail = get("history-scope");
    detail.textContent = scopeLabel(series);
    if (series.attribution) {
      const terms = doc.createElement("a");
      terms.href = series.termsUrl;
      terms.target = "_blank";
      terms.rel = "noopener noreferrer";
      terms.textContent = ui("原始数据条款");
      detail.append(" " + series.attribution + " ", terms);
    }
    panel.dataset.single = String(single);
    for (const control of [
      picker,
      older,
      newer,
      get("history-chart"),
      get("history-rates"),
    ])
      control.hidden = single;
    get("history-download").textContent = single
      ? ui("导出 CSV")
      : ui("下载全部月份 CSV");
    get("history-only").hidden = !single;
    get("history-only").textContent = single ? months[0].month : "";
    picker.replaceChildren(
      ...months
        .slice()
        .reverse()
        .map(({ month }) => {
          const option = doc.createElement("option");
          option.value = month;
          option.textContent = month;
          return option;
        }),
    );
    bars.replaceChildren();
    const index = months.findIndex(({ month }) => month === selected);
    choose(index < 0 ? months.length - 1 : index);
    panel.hidden = false;
  }

  older.addEventListener("click", () => choose(position - 1));
  newer.addEventListener("click", () => choose(position + 1));
  picker.addEventListener("change", () => {
    choose(data.months.findIndex(({ month }) => month === picker.value));
  });
  get("history-download").addEventListener("click", () => {
    if (data)
      save(
        historyRows(data),
        "traffic-watch-" + new URL(data.url).hostname + "-monthly",
      );
  });
  return { reset, show };
}
