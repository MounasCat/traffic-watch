import { english, errorMessage, ui, locale } from "../locale.js";
import { syncRange } from "../showcase/feedback.js";
import { setDigits } from "../showcase/digits.js";
import { download } from "../export.js";
import { bestMetric, timeline, isoDay } from "../periods.js";
import { paintChart } from "../traffic-chart.js";
import { normalizeSites, comparisonPath, readComparison } from "./links.js";
import { weekDelta } from "./metrics.js";
import { get, number, node, changeLabel, labelFor } from "./presentation.js";
import { comparisonRows } from "./export-rows.js";

const day = 86400000;
const colors = ["#4564ef", "#0b9986", "#df7840", "#af57c8"];
const schools = ["suda.edu.cn", "nju.edu.cn", "seu.edu.cn"];

export function setupComparison({ lookup, dark, replace, collect }) {
  let matches = [],
    generation = 0;
  const canvas = get("compare-chart");
  const samples = Array.from(
    document.querySelectorAll("[data-compare]"),
    (button) => ({
      button,
      urls: normalizeSites(button.dataset.compare.split(/\s+/)),
    }),
  );
  function markSample(urls) {
    for (const sample of samples)
      sample.button.setAttribute(
        "aria-pressed",
        String(
          urls.length === sample.urls.length &&
            urls.every((url, i) => url === sample.urls[i]),
        ),
      );
  }
  let selectedTime;
  function renderComparison() {
    const metric = get("compare-metric").value;
    const rank = metric === "history";
    const annual = metric === "years";
    const series = matches.map((row) => row[metric]);
    const points = series.flat();
    const { times, selected, coverage } = timeline(matches, metric);
    if (!times.includes(selectedTime)) selectedTime = selected;
    const slider = get("compare-period");
    slider.max = String(Math.max(0, times.length - 1));
    slider.value = String(Math.max(0, times.indexOf(selectedTime)));
    slider.hidden = times.length < 2;
    syncRange(slider);
    const label = (t) =>
      annual ? isoDay(t).slice(0, 4) + ui(" 年") : isoDay(t);
    const period = points.length ? label(selectedTime) : "";
    const rolling = metric === "rolling" || metric === "sessions";
    slider.setAttribute("aria-valuetext", period);
    setDigits(get("compare-date"), rolling ? ui("截至 ") + period : period);
    get("compare-date").hidden = !points.length;
    get("compare-frame").hidden = !points.length;
    const notes = {
      history: ui("名次越靠上，排名越高。按 Tranco 榜单日期对齐。"),
      daily: ui("小时记录按完整 UTC 日汇总，日记录沿用来源日期。"),
      years: ui("政府网站年报按自然年统计。不同网站的统计范围可能不同。"),
      rolling: ui(
        "美国 DAP 截至所选日期的 30 天浏览量。相邻窗口有重叠，不能累加。",
      ),
      sessions: ui(
        "美国 DAP 截至所选日期的 30 天访问次数。相邻窗口有重叠，不能累加。",
      ),
    };
    get("compare-note").textContent = points.length
      ? notes[metric] +
        (coverage < matches.length
          ? ui(" 没有所有站点都覆盖的日期，缺失值以横线标出。")
          : "")
      : ui("所选指标暂无时间序列，可在下表查看其他数据。");
    const legend = get("compare-legend");
    // Retain the cells across date changes, including keyboard scrubbing.
    if (
      legend.children.length !== matches.length ||
      matches.some((row, i) => legend.children[i].dataset.url !== row.url)
    ) {
      legend.replaceChildren(
        ...matches.map((row, i) => {
          const card = node("div", "");
          card.dataset.url = row.url;
          const name = node("span", labelFor(row));
          name.className = "series-name series-" + i;
          card.append(name, node("strong", ""));
          return card;
        }),
      );
    }
    const unit = rank
      ? english
        ? ""
        : " 名"
      : metric === "sessions"
        ? ui(" 次")
        : " PV";
    matches.forEach((row, i) => {
      const value = series[i].find((p) => p.time === selectedTime)?.views;
      setDigits(
        legend.children[i].children[1],
        value == null
          ? "—"
          : (rank && english ? "#" : "") + number.format(value) + unit,
      );
    });
    if (points.length)
      paintChart(
        canvas,
        points.sort((a, b) => a.time - b.time),
        {
          lines: series,
          colors,
          rank,
          interval: annual ? 366 * day : day,
          selectedTime,
          ratio: window.devicePixelRatio || 1,
          selectedPoint: null,
          formatTime: label,
          formatNumber: (n) =>
            rank
              ? String(n)
              : Intl.NumberFormat(locale, { notation: "compact" }).format(n),
          dark: dark(),
        },
      );
  }
  function table() {
    const rows = matches.map((row) => {
      const tr = node("tr", "");
      const title = node("td", "");
      const open = node("button", labelFor(row));
      open.onclick = () => lookup(row.url);
      title.append(open);
      if (row.failed) title.append(node("small", ui("查询暂不可用")));
      tr.append(title);
      function cell(value, meta) {
        const td = node(
          "td",
          value == null
            ? "—"
            : typeof value === "number"
              ? number.format(value)
              : value,
        );
        if (value != null && meta) td.append(node("small", meta));
        tr.append(td);
      }
      cell(row.rank, row.rankHost + " · " + row.date);
      cell(changeLabel(weekDelta(row.history, true), true));
      cell(
        row.daily.at(-1)?.views,
        row.source +
          " · " +
          (row.daily.length
            ? new Date(row.daily.at(-1).time).toISOString().slice(0, 10)
            : ""),
      );
      cell(row.pv, ui("DAP · 截至 ") + row.period);
      cell(row.visits, ui("DAP · 截至 ") + row.period);
      const lastYear = row.years.at(-1);
      cell(
        lastYear?.views,
        lastYear
          ? isoDay(lastYear.time).slice(0, 4) + ui(" 年 · 政府年报")
          : null,
      );
      cell(row.links, row.linksHost + " · " + row.linksDate);
      return tr;
    });
    get("compare-rows").replaceChildren(...rows);
  }
  const sameSites = (urls) =>
    urls.length === matches.length &&
    urls.every((url, i) => url === matches[i].url);
  let pendingComparison = null;
  async function compare(shared) {
    const request = ++generation;
    pendingComparison = null;
    let urls;
    try {
      urls =
        shared?.urls ??
        normalizeSites(
          get("compare-input")
            .value.trim()
            .split(/[\s,，]+/),
        );
    } catch (error) {
      get("compare-status").textContent = errorMessage(error);
      return;
    }
    markSample(urls);
    pendingComparison = { sites: JSON.stringify(urls), shared };
    get("compare-status").textContent = ui("正在查询各站数据…");
    if (!sameSites(urls)) get("compare-output").hidden = true;
    const next = await collect(urls);
    if (request !== generation) return;
    const selection = pendingComparison.shared;
    pendingComparison = null;
    matches = next;
    displayComparison(selection, true);
  }
  function displayComparison(shared, rebuild = false) {
    get("compare-output").hidden = false;
    get("compare-status").textContent = matches.some((row) => row.failed)
      ? ui("部分网站暂时无法查询。")
      : "";
    selectedTime = shared?.time;
    get("compare-metric").value = shared?.metric ?? bestMetric(matches);
    if (rebuild) table();
    renderComparison();
    if (shared?.time != null && selectedTime !== shared.time) {
      get("compare-status").textContent += ui(
        " 所选日期没有记录，请查看当前可用日期。",
      );
    }
  }
  get("copy-compare").onclick = async () => {
    const path = comparisonPath(
      matches.map((r) => r.url),
      get("compare-metric").value,
      selectedTime,
    );
    replace(path);
    try {
      await navigator.clipboard.writeText(new URL(path, location.origin).href);
      get("compare-status").textContent = ui(
        "已复制对比链接，包含网站、指标和所选日期。",
      );
    } catch {
      get("compare-status").textContent = ui(
        "对比链接已更新，可复制地址栏中的网址。",
      );
    }
  };
  get("compare-form").onsubmit = (event) => {
    event.preventDefault();
    compare();
  };
  get("compare-input").value = schools.join("  ");
  get("compare-input").addEventListener("input", () => {
    try {
      markSample(
        normalizeSites(
          get("compare-input")
            .value.trim()
            .split(/[\s,，]+/),
        ),
      );
    } catch {
      markSample([]);
    }
  });
  for (const button of document.querySelectorAll("[data-compare]"))
    button.onclick = () => {
      get("compare-input").value = button.dataset.compare;
      compare();
    };
  get("compare-metric").onchange = () => {
    selectedTime = undefined;
    renderComparison();
  };
  get("compare-period").oninput = () => {
    const { times } = timeline(matches, get("compare-metric").value);
    selectedTime = times[Number(get("compare-period").value)];
    renderComparison();
  };
  new ResizeObserver(() => {
    if (matches.length && !get("compare").hidden) renderComparison();
  }).observe(get("compare-frame"));

  get("export-compare").onclick = () =>
    download(comparisonRows(matches), "traffic-comparison");
  function open() {
    try {
      const shared = readComparison(location.hash);
      if (shared) {
        markSample(shared.urls);
        get("compare-input").value = shared.urls.join(" ");
        if (pendingComparison?.sites === JSON.stringify(shared.urls)) {
          // A second shared link may select a different date on the same request.
          pendingComparison.shared = shared;
        } else if (sameSites(shared.urls)) {
          generation++;
          pendingComparison = null;
          displayComparison(shared);
        } else compare(shared);
      } else if (
        !pendingComparison &&
        (!matches.length || get("compare-output").hidden)
      )
        compare();
      else if (matches.length && !get("compare-output").hidden)
        renderComparison();
    } catch (error) {
      generation++;
      pendingComparison = null;
      get("compare-output").hidden = true;
      get("compare-status").textContent = errorMessage(error);
    }
  }
  return { open, renderComparison };
}
