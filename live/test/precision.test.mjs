import assert from "node:assert/strict";
import { test } from "node:test";
import { dailyForecast, example, sectors } from "../src/daily-predict.js";
import { dailyCounter } from "../src/counter-report.js";
import { snapshot, profileFor } from "../src/domestic.js";
import { annualReport } from "../src/cn-reports.js";
import { resolveTraffic } from "../src/sources.js";
import results from "../src/data/precision.json" with { type: "json" };
import counters from "../src/data/counter-snapshot.json" with { type: "json" };
import extension from "../src/data/portal-extension.json" with { type: "json" };
import stored from "./fixtures/precision-models.json" with { type: "json" };
const now = Date.parse("2026-12-17T21:00:00Z");

test("portable tree calculation matches native CatBoost for every complete series", () => {
  const checked = new Set();
  for (const r of results.cz.rows) {
    const [code, days] = counters.sites[r[0]];
    assert.equal(r[1], days[4][1]);
    assert.equal(r[2], days[3][1]);
    const { estimate } = dailyForecast(r.at(-1), days.slice(-3));
    assert.equal(estimate, stored.calculator[code], code);
    checked.add(code);
  }
  assert.equal(checked.size, 640);
  for (const name of Object.keys(sectors))
    assert.ok(dailyForecast(name, example(name).days).estimate > 0);
});

test("calculator rejects bad counts, unexpected labels and extrapolation", () => {
  const valid = [
    [10, 20],
    [10, 10],
    [5, 6],
  ];
  for (const row of [
    [0, 0],
    [6, 4],
    [1.1, 2],
    [1, Number.MAX_SAFE_INTEGER],
    [1, NaN],
    [],
    null,
  ]) {
    assert.ok(dailyForecast("shop", [...valid.slice(0, 2), row]).error);
  }
  assert.ok(dailyForecast("shop", valid.slice(1)).error);
  assert.ok(dailyForecast("constructor", valid).error);
  assert.equal(example("__proto__"), null);
});

test("TOPlist is an associated counter, never a first-party site measurement or a page count", async () => {
  const u = new URL("https://www.racingsportscars.com/");
  const r = dailyCounter(u, now);
  assert.equal(r.metric, "counter-days");
  assert.equal(r.facts.length, 5);
  assert.equal(r.asOf, "2026-12-16");
  assert.equal(r.sourceUrl, "https://www.toplist.cz/stat/31507/rss/");
  assert.equal(dailyCounter(u, 0), null);
  for (const name of [
    "other.racingsportscars.com",
    "racingsportscars.com/foo",
    "racingsportscars.com.evil.test",
    "racingsportscars.com/?id=a",
    "constructor",
  ])
    assert.equal(dailyCounter(new URL("https://" + name), now), null);
  const db = {
    prepare: () => ({
      bind: () => ({
        first: async () => null,
        all: async () => ({ results: [] }),
      }),
    }),
  };
  const reply = await resolveTraffic(db, u, "app.example.org", {
    now,
    fetcher: async () => new Response(null, { status: 404 }),
  });
  assert.equal(reply.metric, "counter-days");
  assert.ok(!reply.reports.some((r) => r.pvReference));
});

test("new eligible portals do not supersede measured data and keep county predictions as intervals", () => {
  let adjusted = 0;
  for (const [host, row] of Object.entries(extension.forecasts)) {
    const url = new URL("https://" + host + "/");
    if (annualReport(url)) {
      assert.equal(snapshot.forecasts[host], undefined);
      assert.equal(profileFor(url, null).forecast, undefined);
      continue;
    }
    const forecast = profileFor(url, null).forecast;
    assert.ok(forecast.lower > 0 && forecast.upper > forecast.lower);
    if (row.group === "county") assert.equal(forecast.estimate, undefined);
    if (forecast.peers) {
      adjusted++;
      assert.equal(row.check, "fixed");
      assert.ok(
        forecast.peers.length >= 3 &&
          forecast.peers.every(
            (s) =>
              s.host !== host && new URL(s.source).hostname.endsWith(".gov.cn"),
          ),
      );
    }
    assert.equal(
      profileFor(url, annualReport(new URL("https://suzhou.gov.cn"))).forecast,
      undefined,
    );
  }
  assert.equal(adjusted, 1);
});
