import { nearestPoint } from "../chart-probe.js";
import { changeFor, consecutive, span, windowTotal } from "./model.js";
import { append, button, external, publicLink, select } from "./dom.js";
import {
  dateLabel,
  formatNumber,
  formatTimezone,
  sourceName,
} from "./labels.js";

const compact = new Intl.NumberFormat("en-US", {
  notation: "compact",
  maximumFractionDigits: 2,
}).format;
const signed = new Intl.NumberFormat("en-US", {
  maximumFractionDigits: 1,
  signDisplay: "exceptZero",
}).format;
const width = 1000,
  height = 280;
const valueText = (value, rank) =>
  value == null ? "—" : (rank ? "#" : "") + formatNumber(value);

function svgElement(parent, tag, attrs = {}) {
  const el = parent.ownerDocument.createElementNS(
    "http://www.w3.org/2000/svg",
    tag,
  );
  for (const [key, value] of Object.entries(attrs))
    el.setAttribute(key, String(value));
  parent.append(el);
  return el;
}

function rangeOptions(view) {
  const { cadence, when } = view;
  const choices = [["all", "All dates"]];
  const recent =
    cadence === "hour"
      ? [24, 168]
      : cadence === "month"
        ? [3, 6]
        : cadence === "year"
          ? [3, 5]
          : [7, 30];
  for (const count of recent) {
    if (cadence === "rolling" && when.length <= count) continue;
    const unit = cadence === "rolling" ? "reports" : cadence + "s";
    const end = new Date(when.at(-1));
    if (cadence === "hour") end.setUTCHours(end.getUTCHours() - count);
    else if (cadence === "month") end.setUTCMonth(end.getUTCMonth() - count);
    else if (cadence === "year")
      end.setUTCFullYear(end.getUTCFullYear() - count);
    else end.setUTCDate(end.getUTCDate() - count);
    const start =
      cadence === "rolling"
        ? when.length - count
        : when.findIndex((t) => t > end.getTime());
    if (start > 0 && !choices.some(([id]) => id === String(start)))
      choices.push([String(start), "Last " + count + " " + unit]);
  }
  return choices;
}

export function chartRows(view, dates) {
  const rows = [
    [
      "Requested address",
      "Measured subject",
      "Metric",
      "Period",
      "Time zone",
      "Start",
      "End",
      "Value",
      "Source",
      "Source type",
      "Source URL",
      "Site ID",
    ],
  ];
  for (const time of dates) {
    for (const line of view.lines) {
      const point = line.byTime.get(time);
      rows.push([
        line.address,
        line.name,
        line.metric,
        line.cadence,
        formatTimezone(line.timezone),
        ...span(line.cadence, time),
        point?.value ?? "",
        line.report.source,
        line.report.sourceKind,
        point ? (publicLink(point.url ?? line.report.sourceUrl) ?? "") : "",
        point?.site ?? "",
      ]);
    }
  }
  return rows;
}

// A missing period breaks a line, including when all compared sites lack the
// same day. Singletons get a tiny round-ended stroke at their true position.
export function linePath(line, dates, x, y, scale = 1) {
  let d = "",
    previous = null;
  for (const time of dates) {
    const point = line.byTime.get(time);
    if (!point) {
      previous = null;
      continue;
    }
    const joined =
      previous != null && consecutive(line.cadence, previous, time);
    d +=
      (joined ? "L" : "M") +
      x(time).toFixed(2) +
      " " +
      y(point.value * scale).toFixed(2);
    if (!joined) d += "h0.01";
    previous = time;
  }
  return d;
}

function positions(values, rank) {
  const min = Math.min(...values),
    max = Math.max(...values);
  const step = Math.max(1, Math.ceil(((max - min) * 1.15) / 4));
  const low = Math.max(rank ? 1 : 0, Math.floor((min + max) / 2 - 2 * step));
  const ticks = Array.from({ length: 5 }, (_, i) => low + step * i);
  if (!rank) ticks.reverse();
  let labels = ticks.map(compact);
  if (new Set(labels).size !== ticks.length) labels = ticks.map(formatNumber);
  return {
    labels,
    y: (v) => (height * (v - ticks[0])) / (ticks.at(-1) - ticks[0]),
  };
}

function lineChange(line, time) {
  const change = changeFor(line, time);
  if (!change) return "";
  if (change.positions != null)
    return change.positions === 0
      ? "No change in rank"
      : formatNumber(Math.abs(change.positions)) +
          " places " +
          (change.positions > 0 ? "up" : "down") +
          " vs " +
          change.period;
  return signed(change.percent) + "% · " + change.period;
}

function chartTable(parent, view, dates) {
  const details = append(parent, "details", null, "table-data");
  append(details, "summary", "View data table (" + dates.length + ")");
  // Keep a 360-hour table out of the initial document until requested.
  details.addEventListener("toggle", () => {
    if (!details.open || details.querySelector("table")) return;
    const wrap = append(details, "div", null, "table-wrap");
    wrap.tabIndex = 0;
    wrap.setAttribute("role", "region");
    wrap.setAttribute("aria-label", view.label + " data");
    const table = append(wrap, "table");
    append(
      table,
      "caption",
      view.label + " · " + sourceName(view.source),
      "visually-hidden",
    );
    const headers = append(append(table, "thead"), "tr");
    for (const name of ["Period", ...view.lines.map((line) => line.name)]) {
      append(headers, "th", name).scope = "col";
    }
    const body = append(table, "tbody");
    for (const time of dates.toReversed()) {
      const row = append(body, "tr");
      append(row, "th", dateLabel(view.cadence, time)).scope = "row";
      for (const line of view.lines) {
        const p = line.byTime.get(time);
        const td = append(row, "td");
        const label = valueText(p?.value, view.metric === "rank");
        if (p?.url && publicLink(p.url)) external(td, label, p.url);
        else td.textContent = label;
      }
    }
  });
}

function readings(parent, view, dates, indexed) {
  const row = append(parent, "div", null, "readings");
  const items = view.lines.map((line) => {
    const tile = append(row, "div", null, "reading series-" + line.index);
    const title = append(tile, "div", null, "series-name");
    append(title, "i").setAttribute("aria-hidden", "true");
    append(title, "span", line.name);
    const number = append(tile, "strong");
    const description = append(tile, "p", null, "muted change");
    const total = windowTotal(line, dates);
    if (total != null)
      append(
        tile,
        "p",
        dates.length + "-" + line.cadence + " total · " + formatNumber(total),
        "total",
      );
    return { number, description };
  });
  const date = append(parent, "p", null, "inspected");
  return (time) => {
    const stamp = dateLabel(view.cadence, time);
    date.textContent = stamp;
    const aria = [stamp];
    view.lines.forEach((line, i) => {
      const { number, description } = items[i];
      const value = line.byTime.get(time)?.value;
      const text = valueText(value, view.metric === "rank");
      number.textContent = text;
      if (value == null) description.textContent = "No observation";
      else if (indexed) {
        const base = line.byTime.get(dates[0]).value;
        description.textContent =
          signed((value / base - 1) * 100) + "% since first date";
      } else description.textContent = lineChange(line, time);
      aria.push(line.name + " " + (value == null ? "no observation" : text));
    });
    return aria.join(", ");
  };
}

function singlePeriod(parent, view, time) {
  if (view.lines.length === 1 || view.metric === "rank") {
    append(
      parent,
      "p",
      "One period is available. A trend needs at least two observations.",
      "muted",
    );
    return;
  }
  const max = Math.max(
    1,
    ...view.lines.map((line) => line.byTime.get(time)?.value ?? 0),
  );
  const group = append(parent, "div", null, "bars");
  for (const line of view.lines) {
    const value = line.byTime.get(time)?.value;
    if (value == null) continue;
    const svg = svgElement(group, "svg", {
      "aria-hidden": true,
      class: "series-" + line.index,
    });
    svgElement(svg, "rect", {
      x: 0,
      y: 0,
      width: (value / max) * 100 + "%",
      height: "100%",
      rx: 5,
      fill: "currentColor",
    });
  }
}

function plot(parent, view, dates, indexed) {
  const show = readings(parent, view, dates, indexed);
  const first = dates[0],
    last = dates.at(-1),
    rank = view.metric === "rank";
  if (dates.length === 1) {
    show(first);
    singlePeriod(parent, view, first);
    return;
  }
  const factors = view.lines.map((line) =>
    indexed ? 100 / line.byTime.get(first).value : 1,
  );
  const values = view.lines.flatMap((line, i) =>
    dates.flatMap((time) => {
      const point = line.byTime.get(time);
      return point ? [point.value * factors[i]] : [];
    }),
  );
  const { labels, y } = positions(values, rank);
  const x = (t) => (width * (t - first)) / (last - first);
  const chart = append(parent, "div", null, "plot");
  const yaxis = append(chart, "div", null, "y-axis");
  for (const label of labels) append(yaxis, "span", label);
  const svg = svgElement(chart, "svg", {
    viewBox: "0 0 " + width + " " + height,
    preserveAspectRatio: "none",
    role: "img",
    "aria-label":
      view.label +
      " for " +
      view.lines.map((line) => line.name).join(", ") +
      ". Use the date slider or table for exact values.",
  });
  for (let i = 0; i <= 4; i++) {
    svgElement(svg, "path", {
      class: "grid-line",
      d: "M0 " + (height * i) / 4 + "H" + width,
    });
  }
  view.lines.forEach((line, i) => {
    svgElement(svg, "path", {
      class: "trace series-" + line.index,
      d: linePath(line, dates, x, y, factors[i]),
    });
  });
  const guide = svgElement(svg, "path", { class: "guide" });
  const marks = view.lines.map((line) =>
    svgElement(svg, "path", { class: "marker series-" + line.index }),
  );
  const xaxis = append(chart, "div", null, "x-axis");
  for (const time of [first, last]) {
    const label =
      view.cadence === "rolling"
        ? dateLabel("day", time)
        : dateLabel(view.cadence, time);
    append(xaxis, "span", label);
  }
  const cursor = append(chart, "input");
  cursor.type = "range";
  cursor.min = "0";
  cursor.max = String(dates.length - 1);
  cursor.setAttribute("aria-label", "Inspect a reporting period");
  let selected;
  function inspect(index) {
    if (index === selected) return;
    selected = index;
    const time = dates[index];
    cursor.value = String(index);
    cursor.setAttribute("aria-valuetext", show(time));
    guide.setAttribute("d", "M" + x(time) + " 0V" + height);
    marks.forEach((mark, i) => {
      const point = view.lines[i].byTime.get(time);
      mark.setAttribute(
        "d",
        point
          ? "M" + x(time) + " " + y(point.value * factors[i]) + "h0.01"
          : "",
      );
    });
  }
  const points = dates.map((time) => ({ time }));
  const choose = (event) => {
    const rect = svg.getBoundingClientRect();
    if (rect.width > 0)
      inspect(
        nearestPoint(
          points,
          first + ((last - first) * (event.clientX - rect.left)) / rect.width,
        ),
      );
  };
  svg.addEventListener("pointermove", choose);
  svg.addEventListener("pointerdown", choose);
  cursor.addEventListener("input", () => inspect(Number(cursor.value)));
  cursor.addEventListener("keydown", (event) => {
    if (event.key === "Escape") inspect(dates.length - 1);
  });
  inspect(dates.length - 1);
}

function signals(parent, view) {
  if (view.metric !== "pageviews" || !["hour", "day"].includes(view.cadence))
    return;
  const messages = new Map([
    ["up", "Higher than usual"],
    ["down", "Lower than usual"],
    ["normal", "Within the usual range"],
  ]);
  const group = append(parent, "section", null, "signals");
  append(group, "h3", "Latest complete period");
  if (
    view.lines.length > 1 &&
    view.lines.some(
      (line) =>
        line.report.anomaly && line.report.anomaly.time !== view.when.at(-1),
    )
  )
    append(
      group,
      "p",
      "Each site uses its own latest complete reading. These dates can differ from the comparison.",
      "muted",
    );
  for (const line of view.lines) {
    const p = append(group, "p");
    append(p, "b", line.name + " · ");
    const signal = line.report.anomaly;
    const point = line.byTime.get(signal?.time);
    if (
      !signal ||
      !point ||
      !messages.has(signal.direction) ||
      ![signal.lower, signal.upper, signal.historical].every(Number.isFinite) ||
      signal.lower > signal.upper ||
      signal.historical <= 0
    ) {
      append(p, "span", "No anomaly assessment available.");
      continue;
    }
    append(
      p,
      "strong",
      messages.get(signal.direction),
      signal.direction === "normal" ? "normal" : "unusual",
    );
    append(
      p,
      "span",
      " · " +
        formatNumber(point.value) +
        " PV on " +
        dateLabel(view.cadence, signal.time) +
        ". Reference range " +
        formatNumber(signal.lower) +
        " to " +
        formatNumber(signal.upper) +
        " PV across " +
        signal.historical +
        " comparable periods.",
    );
  }
}

// Keep the currently focused controls mounted while adjusting the displayed
// period. CSV always contains the original counts, including in indexed mode.
export function renderChart(parent, views, exportFile) {
  const panel = append(parent, "section", null, "panel chart");
  const top = append(panel, "div", null, "section-top");
  const title = append(top, "h3");
  const tools = append(top, "div", null, "chart-tools");
  if (views.length > 1)
    select(
      tools,
      "Choose a series",
      views.map((v, i) => [String(i), v.label + " · " + sourceName(v.source)]),
      (value) => choose(views[Number(value)]),
    );
  const options = append(tools, "div", null, "chart-tools");
  const content = append(panel, "div");
  function choose(view) {
    options.replaceChildren();
    title.textContent = view.label;
    const ranges = rangeOptions(view);
    let start = 0,
      indexed = false,
      sharedOnly = false;
    if (ranges.length > 1)
      select(options, "Date range", ranges, (value) => {
        start = Number(value);
        draw();
      });
    // A three- or four-site group may have pairwise overlap but no date
    // shared by everyone. Let readers restrict it without another lookup.
    const shared = (time) => view.lines.every((line) => line.byTime.has(time));
    const filter =
      view.lines.length > 2 &&
      !view.when.every(shared) &&
      button(options, "All sites present", () => {
        sharedOnly = !sharedOnly;
        draw();
      });
    const visible = () => {
      const dates = view.when.slice(start);
      return sharedOnly ? dates.filter(shared) : dates;
    };
    const indexable =
      view.lines.length > 1 && view.metric !== "rank" && view.when.length > 1;
    const mode =
      indexable &&
      button(options, "Index to 100", () => {
        indexed = !indexed;
        draw();
      });
    const csv = button(options, "CSV", () =>
      exportFile(chartRows(view, visible()), "traffic-watch-" + view.metric),
    );
    csv.setAttribute("aria-label", "Download chart data as CSV");
    function draw() {
      const dates = visible();
      if (filter) filter.setAttribute("aria-pressed", String(sharedOnly));
      csv.disabled = !dates.length;
      if (mode) {
        mode.disabled =
          dates.length < 2 ||
          view.lines.some((line) => !(line.byTime.get(dates[0])?.value > 0));
        if (mode.disabled) indexed = false;
        mode.setAttribute("aria-pressed", String(indexed));
        mode.title = mode.disabled
          ? "Needs a positive first reading for each site"
          : "Use 100 for each site's first reading";
      }
      content.replaceChildren();
      if (!dates.length) {
        append(
          content,
          "p",
          "No dates cover every site in this range. Try a wider range or clear the all-sites filter.",
          "muted",
        );
        return;
      }
      const info = [sourceName(view.source), formatTimezone(view.timezone)];
      if (view.metric === "counter-pageviews")
        info.push("Each counter can cover part of a website or multiple sites");
      if (view.metric === "rank")
        info.push("Lower ranks indicate higher popularity");
      if (view.cadence === "rolling")
        info.push("End dates of overlapping 30-day windows");
      if (indexed)
        info.push(
          "The first point is 100 for each site. Totals below show original values.",
        );
      append(content, "p", info.filter(Boolean).join(" · "), "muted");
      plot(content, view, dates, indexed);
      chartTable(content, view, dates);
      signals(content, view);
    }
    draw();
  }
  choose(views[0]);
}
