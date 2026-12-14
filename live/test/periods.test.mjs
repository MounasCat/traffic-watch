import test from "node:test";
import assert from "node:assert/strict";
import {
  bestMetric,
  timeline,
  withYearChange,
  periodChange,
  signedPercent,
} from "../src/periods.js";
import {
  siteSummary,
  dropAlert,
  watchReading,
  readComparison,
  comparisonPath,
  csvText,
} from "../src/workspace.js";
import { annualReport, annualIndex } from "../src/cn-reports.js";

const gov = "https://www.suzhou.gov.cn/";
const now = Date.parse("2026-12-12T09:00Z");
const day = 86400000;
const url = "https://www.nasa.gov/";
function sample(windows, datasetEnd = windows.at(-1).end) {
  return siteSummary(url, {
    reports: [
      {
        source: "美国 DAP",
        metric: "visits",
        windows,
        datasetEnd,
        asOf: windows.at(-1).end,
        facts: [{ value: 10 }, { value: 70 }],
      },
    ],
  });
}

test("annual comparison never skips a year or combines different portal IDs", () => {
  const records = withYearChange([
    { site: "a", year: 2025, pv: 5 },
    { site: "b", year: 2024, pv: 10 },
    { site: "a", year: 2023, pv: 25 },
  ]);
  assert.equal(records[0].change, null);
  const r = withYearChange(annualIndex()).find(
    (x) => x.host === "www.suzhou.gov.cn" && x.year === 2025,
  );
  const row = siteSummary(gov, { reports: [annualReport(new URL(gov))] });
  const next = watchReading(row, now);
  assert.equal(next.value, 19519093);
  assert.equal(next.change, r.change);
  assert.ok(Number.isFinite(next.change));
  assert.equal(next.fresh, true);
  assert.equal(watchReading(row, Date.parse("2027-01-02")).fresh, false);
  assert.equal(signedPercent(null), "—");
  assert.equal(
    periodChange(
      [
        { time: Date.UTC(2024, 11, 31), views: 4, site: "a" },
        { time: Date.UTC(2025, 11, 31), views: 2, site: "b" },
      ],
      true,
    ),
    null,
  );
});

test("overlapping observations, stale hosts, zero baselines and gaps do not create alerts", () => {
  const a = { end: "2026-11-11", views: 100, visits: 15 },
    b = { end: "2026-12-10", views: 150, visits: 20 },
    c = { end: "2026-12-11", views: 70, visits: 10 };
  assert.equal(watchReading(sample([b, c]), now).change, null);
  assert.equal(watchReading(sample([{ ...a, views: 0 }, c]), now).change, null);
  const latest = watchReading(sample([a, b, c]), now);
  assert.equal(latest.change, -30);
  assert.equal(dropAlert(latest.change, 30, latest.fresh), true);
  assert.equal(dropAlert(latest.change, 31, latest.fresh), false);
  assert.equal(watchReading(sample([a, c], "2026-12-12"), now).fresh, false);
  assert.equal(dropAlert(-100, 20, false), false);
  assert.equal(dropAlert(null, 20, true), false);
});
test("daily alerts compare two complete weeks and retain real zeros", () => {
  const points = Array.from({ length: 14 }, (_, i) => ({
    time: Date.parse("2026-12-11") - (13 - i) * day,
    views: i >= 7 ? 0 : 10,
  }));
  const summary = () =>
    watchReading(
      siteSummary(url, {
        reports: [
          {
            bucket: "day",
            source: "Test",
            metric: "pageviews",
            summary: { last: points.at(-1) },
            points,
          },
        ],
      }),
      now,
    );
  assert.equal(summary().value, 0);
  assert.equal(summary().change, -100);
  points.splice(9, 1);
  assert.equal(summary().change, null);
  assert.equal(summary().label, "最新日 PV");
});
test("date selector prefers latest shared observed date and separates visits from PV", () => {
  const a = { end: "2026-11-11", views: 100, visits: 15 },
    b = { end: "2026-12-11", views: 70, visits: 10 };
  const rows = [sample([a, b]), sample([a])];
  assert.equal(bestMetric(rows), "rolling");
  assert.equal(timeline(rows, "rolling").selected, Date.parse(a.end));
  assert.equal(rows[0].sessions[0].views, 15);
  assert.equal(rows[0].rolling[0].views, 100);
  assert.equal(timeline(rows, "daily").coverage, 0);
});
test("comparison links preserve metric and date but discard tracking parameters", () => {
  const path = comparisonPath(
    [gov + "?token=secret", url + "#notes"],
    "years",
    Date.UTC(2025, 11, 31),
  );
  assert.ok(!path.includes("secret") && !path.includes("notes"));
  assert.deepEqual(readComparison(path.slice(1)), {
    urls: [gov, url],
    metric: "years",
    time: Date.UTC(2025, 11, 31),
  });
  assert.throws(() =>
    readComparison("#compare?site=127.0.0.1&site=example.com"),
  );
  assert.throws(() =>
    readComparison("#compare?site=example.com&site=example.com"),
  );
  assert.equal(
    readComparison(
      "#compare?site=nasa.gov&site=cdc.gov&metric=constructor&date=bad",
    ).metric,
    null,
  );
  assert.ok(csvText([["  =formula", -20]]).includes('"\'  =formula","-20"'));
});
