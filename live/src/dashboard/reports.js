import { append, button, external, publicLink } from "./dom.js";
import { renderChart } from "./chart.js";
import { displayAddress } from "./io.js";
import {
  explanation,
  factText,
  formatNumber,
  formatTimezone,
  labelFor,
  sourceName,
  statusNames,
} from "./labels.js";
import { counterHosts, subject, viewsFor } from "./model.js";

function coverageName(report) {
  return (
    counterHosts(report)?.join(", ") ??
    subject(report)?.name ??
    report.measuredHost
  );
}

function factRows(url, reports) {
  const rows = [
    [
      "Requested address",
      "Measured subject",
      "Source",
      "Metric",
      "Period start",
      "As of",
      "Label",
      "Value",
      "Unit",
      "Source URL",
      "Original note",
    ],
  ];
  for (const r of reports) {
    for (const f of r.facts) {
      rows.push([
        url,
        coverageName(r),
        r.source,
        r.metric,
        r.periodStart,
        r.asOf,
        f.label,
        f.value,
        f.unit,
        publicLink(r.sourceUrl),
        r.note,
      ]);
    }
  }
  return rows;
}

function reportFacts(parent, r) {
  const facts = r.facts.map((fact) => factText(fact, r.metric));
  if (r.ranking) {
    facts.unshift(
      ["Rank", "#" + formatNumber(r.ranking.rank)],
      ["List size", formatNumber(r.ranking.coverage)],
    );
  }
  if (facts.length) {
    const list = append(parent, "dl");
    for (const [label, value] of facts) {
      append(list, "dt", label);
      append(list, "dd", value);
    }
  }
  // Original notes keep scope exceptions and publisher-specific wording
  // accessible even when there is no safe automated interpretation.
  if (
    r.note ||
    sourceName(r.source) !== r.source ||
    r.facts.some((f) => /\p{Script=Han}/u.test(f.label))
  ) {
    const raw = append(parent, "details", null, "original");
    append(raw, "summary", "Original labels and notes");
    const text = append(raw, "div");
    if (/\p{Script=Han}/u.test(r.note ?? r.source)) text.lang = "zh-CN";
    append(text, "p", r.source);
    for (const f of r.facts)
      append(text, "p", [f.label, f.value ?? "—", f.unit].join(" "));
    if (r.note) append(text, "p", r.note);
  }
}

function reportCard(parent, r, requested) {
  const card = append(parent, "article", null, "panel report");
  const meta = append(card, "div", null, "section-top");
  append(meta, "p", labelFor(r.metric), "eyebrow");
  external(meta, "Source", r.sourceUrl);
  meta
    .querySelector("a")
    ?.setAttribute(
      "aria-label",
      "Source for " + sourceName(r.source) + " · " + coverageName(r),
    );
  append(card, "h4", sourceName(r.source));
  append(card, "p", "Coverage · " + coverageName(r), "muted");
  if (
    requested.pathname !== "/" &&
    publicLink(r.url) &&
    new URL(r.url).pathname === "/"
  )
    append(
      card,
      "p",
      "This report covers the website as a whole. The requested page may account for only part of that total.",
      "muted",
    );
  const period = [r.periodStart, r.asOf].filter(Boolean).join(" – ");
  const dates = [period, formatTimezone(r.timezone)]
    .filter(Boolean)
    .join(" · ");
  if (dates) append(card, "p", dates, "muted");
  if (r.points.length) {
    const unit =
      { hour: "hourly", day: "daily", month: "monthly" }[r.bucket] ?? "";
    const partial = r.bucket === "hour" && r.sourceKind === "first-party";
    const count = [
      formatNumber(r.points.length),
      unit,
      r.points.length === 1 ? "reading" : "readings",
    ]
      .filter(Boolean)
      .join(" ");
    append(
      card,
      "p",
      count + (partial ? ". The chart omits the current hour." : ""),
    );
  }
  const note = explanation(r);
  if (note) append(card, "p", note, "context");
  reportFacts(card, r);
}

function renderSources(parent, result, exportFile, isComparison) {
  const { data, url, error } = result;
  const region = append(parent, "section", null, "sources");
  const heading = append(region, "div", null, "section-top");
  append(heading, "h3", displayAddress(url));
  const target = new URL(url);
  function historyLink(label) {
    if (target.pathname !== "/") return;
    const link = append(append(region, "p", null, "muted"), "a", label);
    link.href = "/en/check#domain=" + encodeURIComponent(target.hostname);
  }
  if (error) {
    append(region, "p", error, "problem");
    historyLink("Try a historical snapshot");
    return;
  }
  const status = append(
    heading,
    "p",
    statusNames.get(data.status) ?? data.status,
    "availability",
  );
  status.dataset.status = data.status;
  if (!data.reports.length) {
    append(
      region,
      "p",
      data.status === "empty"
        ? "No source returned a matching report. Traffic could still be substantial."
        : "No report could be loaded. Some upstream sources are unavailable.",
    );
  }
  historyLink(
    data.reports.length
      ? "Check historical pageviews"
      : "Try a historical snapshot",
  );
  const coverage = append(region, "details", null, "coverage");
  coverage.open = data.reports.length === 0;
  append(
    coverage,
    "summary",
    data.reports.length +
      " " +
      (data.reports.length === 1 ? "report" : "reports") +
      " · Check source availability",
  );
  const list = append(coverage, "dl");
  for (const row of data.sources) {
    append(list, "dt", sourceName(row.source));
    append(list, "dd", statusNames.get(row.status) ?? row.status);
  }
  if (!data.reports.length) return;
  // In a comparison keep the chart and coverage visible first. A single
  // address presents all reports, including ones without a numeric series.
  const details = isComparison
    ? append(region, "details", null, "report-details")
    : region;
  if (isComparison) append(details, "summary", "Read individual reports");
  const grid = append(details, "div", null, "report-grid");
  for (const report of data.reports) reportCard(grid, report, target);
  if (data.reports.some((r) => r.facts.length))
    button(
      details,
      "Download source facts (CSV)",
      () => exportFile(factRows(url, data.reports), "traffic-watch-facts"),
      "quiet-button",
    );
}

export function renderReports(
  parent,
  results,
  { now = Date.now(), sample = false, exportFile },
) {
  const { singles, comparisons } = viewsFor(results, now);
  const top = append(parent, "div", null, "result-header");
  append(top, "h2", sample ? "Archived example" : "Traffic reports");
  if (sample) {
    const { periodStart, asOf } = results[0].data.reports[0];
    append(
      top,
      "p",
      "Wikimedia demo · " + periodStart + " to " + asOf + " · No live request",
      "muted",
    );
  } else
    append(
      top,
      "p",
      "Checked " +
        new Date(now).toISOString().slice(0, 16).replace("T", " ") +
        " UTC · Reporting periods vary by source.",
      "muted",
    );
  const tabs = append(parent, "div", null, "tabs");
  tabs.setAttribute("role", "group");
  tabs.setAttribute("aria-label", "Report views");
  const content = append(parent, "div");
  function show(index) {
    content.replaceChildren();
    const comparing = index < 0;
    [...tabs.children].forEach((b, i) =>
      b.setAttribute("aria-pressed", String(i === index + 1)),
    );
    const views = comparing ? comparisons : singles[index];
    if (views.length) {
      renderChart(content, views, exportFile);
      if (comparing)
        append(
          content,
          "p",
          "Only periods shared by at least two matching subjects are plotted. A dash means the value is missing. Duplicate subjects count once.",
          "muted footnote",
        );
    } else if (comparing) {
      append(
        content,
        "p",
        "No common series to plot. Comparison needs two distinct subjects with matching sources, metrics, time zones and reporting dates. Open an individual report for more detail.",
        "panel",
      );
    } else if (results[index].data?.reports.length) {
      append(
        content,
        "p",
        "These sources supplied no complete chart series. Read the published figures below.",
        "muted",
      );
    }
    results.forEach((result, i) => {
      if (comparing || i === index)
        renderSources(content, result, exportFile, comparing);
    });
  }
  if (results.length > 1) {
    button(tabs, "Compare", () => show(-1));
    results.forEach((result, i) => {
      const tab = button(tabs, displayAddress(result.url), () => show(i));
      tab.title = result.url;
    });
    show(-1);
  } else {
    tabs.hidden = true;
    show(0);
  }
}
