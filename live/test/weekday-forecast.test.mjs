import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import test from "node:test";
import {
  forecastMonth,
  parseDaily,
  weekdayError,
} from "../src/weekday-forecast.js";

const now = new Date(2026, 11, 22);
const series = (n) => Array.from({ length: n }, (_, i) => i);
const dateRow = (month, i, value) =>
  month + "-" + String(i + 1).padStart(2, "0") + "," + value;
const parse = (text, month = "2024-02") => parseDaily(text, month, now);

test("align the last four weeks with the following first day, preserving fractional daily predictions", () => {
  const january = Object.freeze(series(31).map((i) => i + 1));
  const result = forecastMonth("2024-01", january, now);
  assert.equal(result.sourceMonth, "2024-01");
  assert.equal(result.month, "2024-02");
  assert.equal(result.days, 29);
  assert.equal(result.baseline, 496);
  // Jan 4, 11, 18 and 25 align with Feb 1. No target-month values.
  assert.deepEqual(
    result.daily,
    series(29).map((i) => 18.875 + (i % 7)),
  );
  assert.equal(result.estimate, 631);
  const changed = forecastMonth("2024-01", [0, 0, 0, ...january.slice(3)], now);
  assert.equal(changed.baseline, 490);
  assert.deepEqual(changed.daily, result.daily);
  assert.equal(changed.estimate, result.estimate);
  assert.deepEqual(forecastMonth("2024-02", Array(29).fill(0), now), {
    sourceMonth: "2024-02",
    month: "2024-03",
    days: 31,
    baseline: 0,
    estimate: 0,
    daily: Array(31).fill(0),
  });
});

test("ties follow Python round once at the monthly level", () => {
  for (const [pv, expected] of [
    [1, 0],
    [3, 2],
    [5, 2],
    [7, 4],
  ]) {
    const rows = Array(31).fill(0);
    rows[3] = pv;
    const result = forecastMonth("2023-01", rows, now);
    assert.equal(result.daily[0], pv / 8);
    assert.equal(
      result.daily.reduce((s, v) => s + v, 0),
      pv / 2,
    );
    assert.equal(result.estimate, expected);
  }
});

test("the Gregorian calendar handles century leap rules, short years and December rollover", () => {
  for (const [sourceMonth, sourceDays, targetMonth, days] of [
    ["0001-12", 31, "0002-01", 31],
    ["0004-01", 31, "0004-02", 29],
    ["0100-01", 31, "0100-02", 28],
    ["1900-01", 31, "1900-02", 28],
    ["2000-01", 31, "2000-02", 29],
    ["2023-02", 28, "2023-03", 31],
    ["2024-02", 29, "2024-03", 31],
    ["2024-03", 31, "2024-04", 30],
    ["2024-06", 30, "2024-07", 31],
    ["2025-12", 31, "2026-01", 31],
  ]) {
    const result = forecastMonth(sourceMonth, Array(sourceDays).fill(5), now);
    assert.equal(result.month, targetMonth);
    assert.equal(result.days, days);
    assert.equal(result.daily.length, days);
    assert.equal(result.estimate, 5 * days);
    assert.equal(result.baseline, 5 * sourceDays);
  }
});

test("all start weekdays align across month boundaries with and without February 29", () => {
  const weekday = (year, month, day) =>
    new Date(Date.UTC(year, month, day)).getUTCDay();
  for (const year of [2023, 2024]) {
    for (let m = 0; m < 12; m++) {
      const source = year + "-" + String(m + 1).padStart(2, "0");
      const length = new Date(Date.UTC(year, m + 1, 0)).getUTCDate();
      const input = series(length).map((i) => weekday(year, m, i + 1));
      const result = forecastMonth(source, input, now);
      const nextLength = new Date(Date.UTC(year, m + 2, 0)).getUTCDate();
      assert.deepEqual(
        result.daily,
        series(nextLength).map((i) => weekday(year, m + 1, i + 1)),
      );
    }
  }
});

test("invalid dates and local months that have not closed fail in both entry points", () => {
  for (const month of [
    null,
    202401,
    "",
    "0000-01",
    "9999-12",
    "2024-1",
    "2024-00",
    "2024-13",
    "2024-12-01",
    " 2024-01",
    "2024-01 ",
  ]) {
    assert.throws(() => parse("1", month), { code: "month" });
    assert.throws(() => forecastMonth(month, [], now), { code: "month" });
  }
  const daily = Array(31).fill(1);
  const before = new Date(2025, 11, 31, 23, 59, 59, 999);
  const after = new Date(2026, 0, 1, 0, 0, 0);
  for (const month of ["2025-12", "2026-01", "2028-05"]) {
    assert.throws(() => parseDaily(daily.join(","), month, before), {
      code: "incomplete",
    });
    assert.throws(() => forecastMonth(month, daily, before.getTime()), {
      code: "incomplete",
    });
  }
  assert.deepEqual(parseDaily(daily.join("\n"), "2025-12", after), daily);
  assert.equal(forecastMonth("2025-12", daily, after).month, "2026-01");
});

test("accept only a full series in one consistent layout, including zero and a single line ending", () => {
  const daily = series(29);
  const rows = daily.map((v) => dateRow("2024-02", v, v));
  for (const text of [
    daily.join("\n"),
    daily.join("\r\n") + "\r\n",
    daily.join("\r"),
    daily.join(", "),
    "\uFEFF" + daily.join(",") + "\n",
    rows.join("\n"),
    "date,pv\r\n" + rows.join("\r\n"),
    "\uFEFF Date , PV \n" + rows.join("\n") + "\n",
    '"date","pv"\n' +
      rows.map((row) => '"' + row.replace(",", '","') + '"').join("\n"),
  ])
    assert.deepEqual(parse(text), daily);
  for (const text of [
    null,
    "",
    " ",
    "\n",
    "\n" + rows.join("\n"),
    rows.join("\n") + "\n\n",
    daily.join(",") + ",",
    daily.join(",").replace(",1,", ",,"),
    daily.join("\n").replace("\n1\n", "\n\n"),
    daily.join("\n").replace("\n1\n", "\n1,234\n"),
    daily.join(",") + "\n1,2",
    rows.join("\n") + "\n2024-03-01,40",
    "date,pv,visits\n" + rows.join("\n"),
    "date,pv\n" + rows.join("\n") + "\n,",
    "date,visits\n" + rows.join("\n"),
    rows.join("\n").replace("2024-02-10,9", "2024-02-10,9,1"),
    rows.join("\n").replace("2024-02-10,9", "2024-02-10,"),
    rows.join("\n").replace("2024-02-10,9", "9"),
    rows.join("\n").replace("2024-02-10,9", '"2024-02-10","1,234"'),
  ])
    assert.throws(() => parse(text), RangeError);
  for (const n of [28, 30, 256]) {
    assert.throws(() => parse(series(n).join(",")), {
      code: "length",
      expected: 29,
    });
    assert.throws(() => parse(series(n).join("\n")), {
      code: "length",
      expected: 29,
    });
  }
});

test("ISO rows must cover each selected date once in chronological order", () => {
  const rows = series(29).map((i) => dateRow("2024-02", i, i));
  for (const wrong of [
    "2024-02-09",
    "2024-02-11",
    "2024-02-30",
    "2024-2-10",
    "2024/02/10",
    "2023-02-10",
    "2024-03-10",
    "date",
  ]) {
    const text = "date,pv\n" + rows.with(9, wrong + ",9").join("\n");
    assert.throws(() => parse(text), {
      code: "date",
      line: 11,
      expected: "2024-02-10",
    });
  }
  assert.throws(() => parse(rows.slice(0, -1).join("\n")), {
    code: "length",
    expected: 29,
  });
  assert.throws(() => parse(rows.toReversed().join("\n")), {
    code: "date",
    line: 1,
  });
});

test("reject missing, non-integer, negative and unsafe counts before forecasting", () => {
  const rows = series(29);
  for (const value of [
    "1e2",
    "5.0",
    "-1",
    "+1",
    "0x10",
    "３",
    "NaN",
    "=2+3",
    "12x",
    "Infinity",
  ]) {
    assert.throws(() => parse(rows.with(3, value).join("\n")), {
      code: "value",
      line: 4,
    });
  }
  for (const value of [
    "1",
    null,
    undefined,
    false,
    -1,
    NaN,
    Infinity,
    1.2,
    0n,
  ]) {
    assert.throws(() => forecastMonth("2024-02", rows.with(0, value), now), {
      code: "value",
      day: 1,
    });
  }
  assert.throws(() => forecastMonth("2024-02", new Array(29), now), {
    code: "value",
    day: 1,
  });
  for (const wrong of [
    rows.slice(1),
    [0, ...rows],
    null,
    {},
    new Uint16Array(29),
  ])
    assert.throws(() => forecastMonth("2024-02", wrong, now), {
      code: "length",
      expected: 29,
    });
});

test("keep exact eighths through large intermediates and reject unrepresentable totals or days", () => {
  const max = Number.MAX_SAFE_INTEGER;
  const rows = Array(31).fill(0);
  const calculate = (daily) => forecastMonth("2023-01", daily, now);
  assert.equal(calculate(rows.with(0, max)).baseline, max);
  assert.equal(calculate(rows.with(24, 2 ** 51)).estimate, 2 ** 52);
  for (const daily of [
    rows.with(0, max + 1),
    rows.with(0, max).with(1, 1),
    rows.with(24, max),
    rows.with(24, 2 ** 51).with(3, 1),
  ])
    assert.throws(() => calculate(daily), { code: "overflow" });
  assert.throws(() => parse(rows.with(0, max + 1).join(","), "2023-01"), {
    code: "overflow",
  });
  assert.throws(
    () => parse(rows.with(0, max).with(1, 1).join("\n"), "2023-01"),
    { code: "overflow" },
  );
});

test("validation messages localize without echoing private values", () => {
  const text = series(29).with(11, "private").join("\n");
  assert.throws(
    () => parse(text),
    (error) => {
      assert.equal(error.code, "value");
      assert.match(error.message, /Line 12/);
      assert.equal(weekdayError(error), error.message);
      assert.match(weekdayError(error, "zh-CN"), /第 12 行/);
      assert.doesNotMatch(error.message + weekdayError(error, "zh"), /private/);
      return true;
    },
  );
  assert.match(weekdayError({ code: "length", expected: 28 }, "zh"), /28 天/);
  assert.match(weekdayError({ code: "constructor" }), /date,pv/);
});

// Reconstruct the exact host set from source-month data. Neither target PV
// nor source days are inputs to any application bundle.
const read = (url) => JSON.parse(readFileSync(url, "utf8"));
for (const [dataset, key, count, hits] of [
  ["cn-months", "previous", 63, 57],
  ["cn-external", "externalPrevious", 27, 22],
]) {
  const input = new URL(
    "../../data/studies/" + dataset + ".json",
    import.meta.url,
  );
  const output = new URL("../src/data/" + dataset + ".json", import.meta.url);
  // A standalone Worker contains the public summaries only. In the full
  // project, missing research inputs must fail the replay rather than skip it.
  if (
    !existsSync(new URL("../../traffic_watch/", import.meta.url)) &&
    !existsSync(input)
  )
    continue;
  test(
    "reproduce all " +
      count +
      " frozen Python weekday forecasts from " +
      dataset,
    () => {
      const sites = read(input).sites;
      const cases = read(output).cases[key];
      assert.equal(cases.length, count);
      let within = 0;
      for (const row of cases) {
        const [year, month] = row.month.split("-").map(Number);
        const previous = new Date(Date.UTC(year, month - 2, 1))
          .toISOString()
          .slice(0, 7);
        const parts = Object.values(sites[row.host].months[previous].hosts);
        const rows = parts[0].days.map((_, i) =>
          dateRow(
            previous,
            i,
            parts.reduce((sum, part) => sum + part.days[i], 0),
          ),
        );
        const result = forecastMonth(
          previous,
          parse(rows.join("\n"), previous),
          now,
        );
        assert.equal(result.month, row.month);
        assert.equal(result.baseline, row.baseline);
        assert.equal(result.estimate, row.estimate, row.host + " " + row.month);
        if (
          5 * Math.max(row.actual, result.estimate) <
          9 * Math.min(row.actual, result.estimate)
        )
          within++;
      }
      assert.equal(within, hits);
    },
  );
}

// The five newly verified months contain two complete consecutive pairs.
// These cases remain outside both earlier benchmark panels.
const extraFile = new URL(
  "../../data/studies/cn-extra-months.json",
  import.meta.url,
);
if (
  existsSync(extraFile) ||
  existsSync(new URL("../../traffic_watch/", import.meta.url))
) {
  test("replay the independent campus guide and product website with June daily counts", () => {
    const input = read(extraFile);
    for (const [host, estimate, actual] of [
      ["bnbutech.cn", 879, 1111],
      ["www.moecard.app", 225, 210],
    ]) {
      const series = input.sites[host].months;
      const daily = series["2026-06"].hosts[host].days;
      const result = forecastMonth("2026-06", daily, now);
      assert.equal(result.month, "2026-07");
      assert.equal(result.baseline, series["2026-06"].pageviews);
      assert.equal(result.estimate, estimate);
      assert.equal(series[result.month].pageviews, actual);
    }
  });
}
