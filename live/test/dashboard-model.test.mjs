import assert from "node:assert/strict";
import test from "node:test";
import { annualReport } from "../src/cn-reports.js";
import { dailyCounter } from "../src/counter-report.js";
import { dapReportsFor } from "../src/dap.js";
import { disclosureReport } from "../src/disclosures.js";
import { auditedMonth } from "../src/sector-report.js";
import { trafficResponse } from "../src/server/reports.js";
import { chartRows, linePath } from "../src/dashboard/chart.js";
import {
  changeFor,
  seriesForReport,
  span,
  viewsFor,
  windowTotal,
} from "../src/dashboard/model.js";
import { factText, sourceName } from "../src/dashboard/labels.js";

const origin = (host) => new URL("https://" + host);
const day = 86400000;
const now = Date.parse("2026-12-22T12:15Z");
const start = Date.parse("2026-12-01");
const stamp = (i) => start + i * day;
const data = (...reports) => {
  const url = reports[0].url;
  return {
    url,
    data: trafficResponse({ targetUrl: url, sources: [], reports }, "traffic"),
  };
};
const standard = (host, overrides = {}) => ({
  url: origin(host).href,
  measuredHost: host,
  metric: "pageviews",
  bucket: "day",
  source: "Simple Analytics",
  sourceKind: "public-analytics",
  sourceTimezone: "UTC",
  points: Array.from({ length: 14 }, (_, i) => ({
    time: stamp(i),
    views: i < 7 ? 10 : 20,
  })),
  ...overrides,
});
const report = (internal) => data(internal).data.reports[0];

test("the chart reads the public response and keeps sources, units, buckets and time zones separate", () => {
  const one = data(standard("a.org"));
  for (const fields of [
    { measuredHost: "a.org" },
    { sourceTimezone: "Europe/Paris" },
    { metric: "visits" },
    { metric: "downloads" },
    { sourceKind: "first-party" },
    { source: "Wikimedia Pageviews" },
    { bucket: "hour" },
    { points: [{ time: stamp(20), views: 22 }] },
  ]) {
    const { comparisons, singles } = viewsFor(
      [one, data(standard("b.org", fields))],
      now,
    );
    assert.equal(comparisons.length, 0, JSON.stringify(fields));
    assert.equal(singles[1].length, 1);
  }
  const {
    comparisons: [view],
  } = viewsFor([one, data(standard("b.org"))], now);
  assert.equal(view.lines.length, 2);
  assert.equal(windowTotal(view.lines[0], view.when), 210);
  assert.equal(changeFor(view.lines[1], stamp(13)).percent, 100);
  assert.equal(changeFor(view.lines[1], stamp(12)), null);
});

test("wiki aliases, article encodings and package aliases do not enter a comparison twice", () => {
  const wiki = (path) =>
    data(
      standard(path.split("/")[0], {
        url: origin(path).href,
        source: "Wikimedia Pageviews",
        sourceKind: "wiki",
      }),
    );
  for (const pair of [
    ["en.wikipedia.org", "en.m.wikipedia.org"],
    ["en.wikipedia.org/wiki/A_B", "en.m.wikipedia.org/wiki/A%20B"],
    ["en.wikipedia.org/wiki/Any", "en.wikipedia.org"],
    ["wikidata.org", "www.wikidata.org"],
  ])
    assert.equal(viewsFor(pair.map(wiki), now).comparisons.length, 0);
  const [view] = viewsFor(
    ["en.wikipedia.org/wiki/A", "en.wikipedia.org/wiki/B"].map(wiki),
    now,
  ).comparisons;
  assert.equal(view.label, "Daily article pageviews");
  assert.equal(view.lines[1].name, "en.wikipedia.org/wiki/B");
  const py = (name) =>
    data(
      standard("pypi.org", {
        source: "PyPI Stats",
        metric: "downloads",
        measuredHost: name,
      }),
    );
  assert.equal(viewsFor([py("ABC.Def"), py("abc_def")]).comparisons.length, 0);
});

test("gaps and conflicting duplicates break lines and invalidate sums without hiding real zeros", () => {
  const site = (name, values) =>
    data(
      standard(name, {
        points: values.map(([i, views]) => ({ time: stamp(i), views })),
      }),
    );
  const {
    comparisons: [view],
    singles,
  } = viewsFor([
    site("a.org", [
      [0, 0],
      [1, 2],
      [1, 2],
      [2, 3],
      [2, 4],
      [2, 3],
      [3, 8],
      [4, -1],
      [5, null],
    ]),
    site("b.org", [
      [1, 3],
      [3, 6],
    ]),
    site("c.org", [
      [0, 4],
      [1, 5],
    ]),
    site("d.org", [[7, 10]]),
  ]);
  assert.deepEqual(view.when, [stamp(0), stamp(1), stamp(3)]);
  assert.equal(view.lines.length, 3);
  assert.equal(singles[3].length, 1);
  assert.equal(windowTotal(view.lines[0], view.when), null);
  assert.equal(windowTotal(view.lines[1], view.when), null);
  assert.equal(windowTotal(view.lines[0], view.when.slice(0, 2)), 2);
  const path = linePath(
    view.lines[0],
    view.when,
    (t) => (t - start) / day,
    (v) => v,
  );
  assert.equal(path, "M0.00 0.00h0.01L1.00 2.00M3.00 8.00h0.01");
  const rows = chartRows(view, view.when);
  assert.equal(rows.length, 10);
  assert.equal(rows[1][7], 0);
  assert.equal(rows[2][7], "");
  assert.equal(rows[9][7], "");
});

test("only completed hourly readings enter a comparison and its export", () => {
  const hour = 3600000;
  const entry = report(
    standard("a.org", {
      bucket: "hour",
      points: Array.from({ length: 50 }, (_, i) => ({
        time: start + i * hour,
        views: i < 24 ? 1 : 2,
      })),
    }),
  );
  const end = start + 47 * hour;
  const [line] = seriesForReport(entry, end + hour + 59000);
  assert.equal(line.points.length, 48);
  assert.equal(changeFor(line, end).percent, 100);
  assert.deepEqual(span("hour", end), [
    "2026-12-02T23:00Z",
    "2026-12-02T23:59Z",
  ]);
  entry.anomaly = { time: end };
  assert.equal(seriesForReport(entry, now)[0].points.length, 48);
  entry.points.splice(20, 1);
  assert.equal(changeFor(seriesForReport(entry, now)[0], end), null);
});

test("US DAP compares exact 30-day windows, never adjacent overlapping totals", async () => {
  const db = {
    prepare: () => ({ bind: () => ({ all: async () => ({ results: [] }) }) }),
  };
  const make = async (host) => data(...(await dapReportsFor(db, origin(host))));
  const nasa = await make("www.nasa.gov");
  const { comparisons } = viewsFor([nasa, await make("www.cdc.gov")], now);
  assert.deepEqual(
    comparisons.map((v) => v.label),
    ["Rolling 30-day pageviews", "Rolling 30-day visits"],
  );
  const pv = comparisons[0],
    dates = pv.when;
  const row = chartRows(pv, dates)[1];
  assert.deepEqual(row.slice(5, 8), ["2026-11-11", "2026-12-10", 223443]);
  const actual = nasa.data.reports[0];
  actual.windows.push(
    { start: "2026-11-10", end: "2026-12-09", pageviews: 123 },
    { start: "2026-10-12", end: "2026-11-10", pageviews: 223443 },
    { start: "2026-11-10", end: "2026-12-10", pageviews: 999 },
    { start: "2026-11-32", end: "2026-12-31", pageviews: 999 },
  );
  const [line] = seriesForReport(actual, now);
  assert.equal(line.points.length, 3);
  assert.equal(changeFor(line, dates[0]).percent, 0);
  assert.equal(changeFor(line, dates[0] - day), null);
  assert.equal(
    windowTotal(
      line,
      line.points.map((p) => p.time),
    ),
    null,
  );
});

test("annual portal history keeps the latest site registration and the original source for each year", () => {
  const city = (host) => data(annualReport(origin(host)));
  const city1 = city("www.suzhou.gov.cn");
  const city2 = city("www.xa.gov.cn");
  const old = city1.data.reports[0].years.at(-1);
  old.site = "other";
  const views = viewsFor([city1, city2], now).comparisons;
  assert.deepEqual(
    views.map((v) => v.metric),
    ["pageviews", "uv", "posts"],
  );
  const pv = views[0];
  assert.equal(pv.when.includes(Date.UTC(old.year, 0, 1)), false);
  const last = chartRows(pv, pv.when).at(-2);
  assert.deepEqual(last.slice(5, 8), ["2025-01-01", "2025-12-31", 19519093]);
  assert.equal(last[11], "3205000002");
  assert.match(last[10], /^https?:\/\//);
  assert.ok(changeFor(pv.lines[0], pv.when.at(-1)).percent < 0);
  assert.equal(windowTotal(pv.lines[0], pv.when), null);
  assert.equal(viewsFor([city("suzhou.gov.cn"), city1]).comparisons.length, 0);
});

test("ACPM and verified public counters require matching dates, scope and exact labels", () => {
  const publisher = (host) => data(auditedMonth(origin(host), now));
  const paper = publisher("lemonde.fr");
  const monthly = viewsFor([paper, publisher("lequipe.fr")]).comparisons;
  assert.deepEqual(
    monthly.map((v) => v.label),
    ["Monthly pageviews", "Monthly visits"],
  );
  assert.deepEqual(chartRows(monthly[0], monthly[0].when)[1].slice(5, 8), [
    "2026-11-01",
    "2026-11-30",
    323007866,
  ]);
  const row = paper.data.reports[0];
  assert.deepEqual(seriesForReport({ ...row, asOf: "2026-11-29" }), []);
  assert.deepEqual(
    seriesForReport({ ...row, facts: row.facts.slice(0, 2) }),
    [],
  );
  const blog = (host) => data(disclosureReport(origin(host)));
  const a = blog("pengs.top"),
    b = blog("hoa.moe");
  const {
    comparisons: [view],
  } = viewsFor([a, b, blog("www.pengs.top"), paper]);
  assert.equal(view.lines.length, 2);
  assert.equal(view.lines[0].name, "pengs.top, www.pengs.top");
  assert.equal(view.lines[0].points[0].value, 2301);
  assert.equal(view.timezone, "Asia/Shanghai");
  const entry = a.data.reports[0];
  assert.deepEqual(
    seriesForReport({ ...entry, note: "Unverified counter" }),
    [],
  );
  assert.deepEqual(
    seriesForReport({ ...entry, measuredHost: "unrelated.org" }),
    [],
  );
  entry.facts[0].label = "Other metric";
  assert.deepEqual(seriesForReport(entry), []);
  assert.deepEqual(span("month", Date.parse("2024-02-01")), [
    "2024-02-01",
    "2024-02-29",
  ]);
});

test("counter-only pageviews, reported popularity and estimated visits have distinct units", () => {
  const entry = report(dailyCounter(origin("auto-moto-klub.cz"), now));
  const [counter] = seriesForReport(entry);
  assert.equal(counter.metric, "counter-pageviews");
  assert.equal(counter.timezone, "Europe/Prague");
  assert.equal(counter.points.at(-1).value, 53562);
  assert.deepEqual(
    seriesForReport({ ...entry, sourceUrl: "https://other.org/stat/99/rss/" }),
    [],
  );
  const rank = report(
    standard("a.org", {
      metric: "rank",
      source: "Tranco",
      sourceKind: "ranking",
      points: [],
      listing: {
        rank: 8,
        date: "2026-12-02",
        history: [
          { date: "2026-12-01", rank: 12 },
          { date: "2026-12-02", rank: 8 },
          { date: "2026-11-30", rank: 0 },
        ],
      },
    }),
  );
  const [line] = seriesForReport(rank);
  assert.equal(line.points.length, 2);
  assert.equal(changeFor(line, stamp(1)).positions, 4);
  assert.equal(windowTotal(line, [stamp(0), stamp(1)]), null);
  const [estimate] = seriesForReport(
    report(
      standard("a.org", {
        metric: "estimated-visits",
        bucket: "month",
        sourceKind: "estimate",
        points: [
          { time: Date.parse("2026-10-01"), views: 0 },
          { time: Date.parse("2026-11-01"), views: 200 },
        ],
      }),
    ),
  );
  assert.equal(estimate.label, "Monthly estimated visits");
  assert.equal(changeFor(estimate, Date.parse("2026-11-01")), null);
});

test("localization keeps unfamiliar scope, qualifiers and units out of inferred series", () => {
  assert.equal(sourceName("Unrecognized publisher"), "Unrecognized publisher");
  assert.deepEqual(
    factText({
      label: "New scope · 月度 PV",
      value: "unknown",
      unit: "2026-01",
    }),
    ["Monthly pageviews · New scope", "unknown 2026-01"],
  );
  assert.deepEqual(
    factText(
      { label: "2025–2026 学年 · 访问量", value: "超过1984.1万次" },
      "campus-annual",
    ),
    ["Reported traffic · 2025–2026 academic year", "Over 19,841,000"],
  );
  assert.equal(
    factText({ label: "总访问量", value: "约6.36万人次" }, "disclosure")[1],
    "About 63,600 person-visits",
  );
  assert.equal(
    factText({ label: "Unrecognized", value: "约6.36万" }, "repository")[1],
    "约6.36万",
  );
});
