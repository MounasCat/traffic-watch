// Normalize the *public* response, not the internal provider objects. Series
// have explicit units, reporting calendars and subjects so that two similar
// looking numbers cannot silently be compared.
import { comparePeriods } from "../comparison.js";

const hour = 3600000;
const day = 24 * hour;
const metrics = new Map([
  ["pageviews", "pageviews"],
  ["visits", "visits"],
  ["estimated-visits", "estimated visits"],
  ["downloads", "downloads"],
  ["counter-pageviews", "counter pageviews"],
  ["rank", "rank"],
  ["uv", "reported visitors"],
  ["posts", "published items"],
]);
const cadences = {
  hour: "Hourly",
  day: "Daily",
  month: "Monthly",
  year: "Annual",
  rolling: "Rolling 30-day",
};
const validDate = (value) => {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return null;
  const time = Date.parse(value);
  return Number.isFinite(time) &&
    new Date(time).toISOString().slice(0, 10) === value
    ? time
    : null;
};
const iso = (time) => new Date(time).toISOString().slice(0, 10);
const positiveCount = (value) =>
  Number.isFinite(value) && value >= 0 && value <= Number.MAX_SAFE_INTEGER;

function cleanPoints(rows) {
  // Do not average a conflict or count duplicate readings twice.
  const seen = new Map();
  for (const row of rows) {
    if (
      !Number.isSafeInteger(row.time) ||
      row.time < 0 ||
      row.time > 8640000000000000 ||
      !positiveCount(row.value)
    )
      continue;
    if (seen.has(row.time) && seen.get(row.time)?.value !== row.value)
      seen.set(row.time, null);
    else seen.set(row.time, row);
  }
  return [...seen.values()].filter(Boolean).sort((a, b) => a.time - b.time);
}

// The API may retain the submitted Wikimedia URL even if two addresses
// select the same project or article upstream.
export function subject(report) {
  if (report.sourceKind === "wiki") {
    try {
      const url = new URL(report.url);
      let project = url.hostname.replace(".m.", ".");
      if (["wikidata.org", "mediawiki.org"].includes(project))
        project = "www." + project;
      if (url.pathname.startsWith("/wiki/")) {
        const title = decodeURIComponent(url.pathname.slice(6)).replaceAll(
          " ",
          "_",
        );
        return { type: "article", name: project + "/wiki/" + title };
      }
      return { type: "host", name: project };
    } catch {
      return null;
    }
  }
  if (report.source === "PyPI Stats")
    return {
      type: "package",
      name: report.measuredHost.toLowerCase().replace(/[-_.]+/g, "-"),
    };
  return { type: "host", name: report.measuredHost };
}

export function counterHosts(report) {
  if (
    report.metric !== "disclosure" ||
    report.sourceKind !== "public-analytics" ||
    !report.source.endsWith(" · Umami 公开统计")
  )
    return null;
  const hosts = report.note
    ?.match(
      /^北京时间完整自然月，统计范围为 ([a-z0-9.、-]+) 的公开计数器。/,
    )?.[1]
    .split("、");
  return hosts?.includes(report.measuredHost) ? hosts : null;
}

export function seriesForReport(report, now = Date.now()) {
  const source = report.source;
  const identity = subject(report);
  if (!identity?.name || !source) return [];
  const output = [];
  function add(metric, cadence, points, options = {}) {
    const rows = cleanPoints(points);
    if (!rows.length) return;
    const timezone =
      options.timezone ??
      report.timezone ??
      (report.sourceKind === "wiki" || cadence === "hour" ? "UTC" : "");
    const label =
      cadences[cadence] +
      (identity.type === "article" ? " article " : " ") +
      metrics.get(metric);
    const key = JSON.stringify([
      metric,
      cadence,
      timezone,
      report.sourceKind,
      options.provider ?? source,
      identity.type,
    ]);
    output.push({
      key,
      metric,
      cadence,
      timezone,
      label,
      report,
      name: options.name ?? identity.name,
      identity: options.site ?? identity.name,
      points: rows,
      byTime: new Map(rows.map((p) => [p.time, p])),
    });
  }
  if (report.metric === "annual-pv") {
    // The registration ID can change. Use the current site's own history only.
    const years = report.years.filter(
      (y) =>
        Number.isInteger(y.year) && y.year >= 1900 && y.year <= 9999 && y.site,
    );
    const latest = years.toSorted((a, b) => b.year - a.year)[0];
    if (!latest) return [];
    for (const metric of ["pageviews", "uv", "posts"])
      add(
        metric,
        "year",
        years
          .filter((y) => y.site === latest.site)
          .map((y) => ({
            time: Date.UTC(y.year, 0, 1),
            value: y[metric],
            url: y.sourceUrl,
            site: y.site,
          })),
        { site: latest.site },
      );
  } else if (report.metric === "visits" && report.windows.length) {
    for (const metric of ["pageviews", "visits"])
      add(
        metric,
        "rolling",
        report.windows.flatMap((row) => {
          const start = validDate(row.start),
            end = validDate(row.end);
          if (start === null || end === null || end - start !== 29 * day)
            return [];
          return [{ time: end, value: row[metric] }];
        }),
      );
  } else if (report.metric === "rank" && report.ranking) {
    const rank = report.ranking;
    add(
      "rank",
      "day",
      [...rank.history, rank]
        .filter((row) => row.rank > 0)
        .map((row) => ({
          time: validDate(row.date),
          value: row.rank,
        })),
    );
  } else if (
    report.metric === "counter-days" &&
    source === "TOPlist · 关联计数器"
  ) {
    // A counter can span multiple hosts. Identity and units refer to the
    // counter itself, so its totals can never be mistaken for site-wide PV.
    const id = report.sourceUrl?.match(
      /^https:\/\/www\.toplist\.cz\/stat\/(\d+)\/rss\/$/,
    )?.[1];
    if (!id) return [];
    add(
      "counter-pageviews",
      "day",
      report.facts.flatMap((fact) => {
        const date = fact.label.match(/^(\d{4}-\d{2}-\d{2}) · 浏览量$/)?.[1];
        if (!date || fact.unit !== "PV") return [];
        return [{ time: validDate(date), value: fact.value }];
      }),
      {
        site: id,
        timezone: "Europe/Prague",
        name: identity.name + " · counter " + id,
      },
    );
  } else if (report.metric === "disclosure" && report.facts.length === 1) {
    // These fixed panels publish a full month and list every included host.
    // Treat unrecognized disclosure wording as text, never as a series.
    const fact = report.facts[0];
    const start = validDate(fact.unit + "-01");
    const hosts = counterHosts(report);
    if (
      start !== null &&
      hosts &&
      fact.label.endsWith(" · 月度 PV") &&
      /^(?:\d+|\d{1,3}(?:,\d{3})+)$/.test(fact.value)
    ) {
      const value = Number(String(fact.value).replaceAll(",", ""));
      if (Number.isSafeInteger(value))
        add("pageviews", "month", [{ time: start, value }], {
          provider: "Umami",
          timezone: "Asia/Shanghai",
          name: hosts.join(", "),
          site: hosts.toSorted().join(","),
        });
    }
  } else if (
    report.metric === "audited-month" &&
    source === "ACPM · 月度认证"
  ) {
    // ACPM provides single-domain calendar totals as facts. Only chart them
    // when the labels, units and exact inclusive dates all agree.
    const start = validDate(report.periodStart);
    const scope = report.facts.filter((f) => f.label === "统计范围");
    if (
      scope.length !== 1 ||
      scope[0].value !== report.measuredHost ||
      start === null ||
      new Date(start).getUTCDate() !== 1
    )
      return [];
    const year = new Date(start).getUTCFullYear(),
      month = new Date(start).getUTCMonth();
    if (Date.UTC(year, month + 1, 0) !== validDate(report.asOf)) return [];
    for (const [metric, label, unit] of [
      ["pageviews", year + " 年 " + (month + 1) + " 月浏览量", "PV"],
      ["visits", "访问次数", "次"],
    ]) {
      const values = report.facts.filter(
        (f) => f.label === label && f.unit === unit,
      );
      if (values.length === 1)
        add(metric, "month", [{ time: start, value: values[0].value }]);
    }
  } else if (
    ["pageviews", "visits", "downloads", "estimated-visits"].includes(
      report.metric,
    ) &&
    ["hour", "day", "month"].includes(report.bucket)
  ) {
    // First-party data may include a live hour. The API anomaly refers to the
    // last completed PV bucket, and the in-progress one must never replace it.
    const boundary = Math.floor(now / hour) * hour;
    const points = report.points.filter(({ time }) => {
      if (report.bucket === "hour")
        return (
          time % hour === 0 &&
          time < boundary &&
          (report.anomaly == null || time <= report.anomaly.time)
        );
      return (
        time % day === 0 &&
        (report.bucket !== "month" || new Date(time).getUTCDate() === 1)
      );
    });
    add(report.metric, report.bucket, points);
  }
  return output;
}

function view(lines, when) {
  const { label, cadence, timezone, metric, report } = lines[0];
  return {
    lines,
    when,
    label,
    cadence,
    timezone,
    metric,
    source: report.source,
  };
}

export function viewsFor(results, now = Date.now()) {
  const all = new Map();
  const singles = results.map((result, index) => {
    const choices = [];
    for (const report of result.data?.reports ?? []) {
      for (const line of seriesForReport(report, now)) {
        line.index = index;
        line.address = result.url;
        choices.push(
          view(
            [line],
            line.points.map((p) => p.time),
          ),
        );
        if (!all.has(line.key)) all.set(line.key, []);
        const group = all.get(line.key);
        // A domain alias, alternate protocol or second path can resolve to
        // the exact same measurements. It never counts as a second site.
        if (
          !group.some(
            (other) =>
              other.index === index || other.identity === line.identity,
          )
        )
          group.push(line);
      }
    }
    return choices;
  });
  const comparisons = [];
  for (const lines of all.values()) {
    if (lines.length < 2) continue;
    const counts = new Map();
    for (const line of lines) {
      for (const { time } of line.points)
        counts.set(time, (counts.get(time) ?? 0) + 1);
    }
    const when = [...counts.keys()]
      .filter((time) => counts.get(time) >= 2)
      .sort((a, b) => a - b);
    if (!when.length) continue;
    comparisons.push(
      view(
        lines.filter((line) => when.some((time) => line.byTime.has(time))),
        when,
      ),
    );
  }
  comparisons.sort(
    (a, b) =>
      b.lines.length - a.lines.length ||
      Number(a.metric === "rank") - Number(b.metric === "rank"),
  );
  return { comparisons, singles };
}

// The rolling figure is a 30-day total at its end date. Never sum its
// overlapping neighbors. The wire format uses UTC midnight for daily labels.
export function span(cadence, time) {
  if (cadence === "hour") {
    const date = new Date(time).toISOString();
    return [date.slice(0, 13) + ":00Z", date.slice(0, 13) + ":59Z"];
  }
  const date = iso(time);
  if (cadence === "rolling") return [iso(time - 29 * day), date];
  if (cadence === "year") return [date, date.slice(0, 4) + "-12-31"];
  if (cadence === "month")
    return [
      date,
      iso(
        Date.UTC(
          new Date(time).getUTCFullYear(),
          new Date(time).getUTCMonth() + 1,
          0,
        ),
      ),
    ];
  return [date, date];
}

export function consecutive(cadence, previous, time) {
  if (cadence === "month" || cadence === "year") {
    const date = new Date(previous);
    return (
      time ===
      Date.UTC(
        date.getUTCFullYear(),
        date.getUTCMonth() + (cadence === "year" ? 12 : 1),
        1,
      )
    );
  }
  return time - previous === (cadence === "hour" ? hour : day);
}

export function changeFor(line, time) {
  const { metric, cadence, points, byTime } = line;
  const row = byTime.get(time);
  if (!row) return null;
  if (metric === "rank") {
    const before = byTime.get(time - day);
    return before
      ? { positions: before.value - row.value, period: "previous day" }
      : null;
  }
  if (cadence === "hour" || cadence === "day") {
    const comparison = comparePeriods(
      points.map((p) => ({ time: p.time, views: p.value })),
      cadence,
      row,
    );
    return comparison?.percent == null
      ? null
      : {
          percent: comparison.percent,
          period:
            cadence === "day" ? "7 days vs prior 7" : "24 hours vs prior 24",
        };
  }
  const date = new Date(time);
  const prior =
    cadence === "rolling"
      ? time - 30 * day
      : Date.UTC(
          date.getUTCFullYear(),
          date.getUTCMonth() - (cadence === "year" ? 12 : 1),
          1,
        );
  const before = byTime.get(prior);
  if (!before?.value) return null;
  return {
    percent: ((row.value - before.value) * 100) / before.value,
    period:
      cadence === "rolling"
        ? "vs prior 30 days"
        : cadence === "year"
          ? "vs prior year"
          : "vs prior month",
  };
}

// Window totals are meaningful only for complete, non-overlapping counts.
// A missing day (even one missing from all sites) suppresses the total.
export function windowTotal(line, dates) {
  if (
    dates.length < 2 ||
    !["hour", "day", "month"].includes(line.cadence) ||
    line.metric === "rank"
  )
    return null;
  let sum = 0;
  for (let i = 0; i < dates.length; i++) {
    const point = line.byTime.get(dates[i]);
    if (!point || (i > 0 && !consecutive(line.cadence, dates[i - 1], dates[i])))
      return null;
    sum += point.value;
  }
  return sum <= Number.MAX_SAFE_INTEGER ? sum : null;
}
