import { test } from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { Miniflare } from "miniflare";
import { tranco } from "../src/rank-history.js";
import { comparePeriods, rankSeries } from "../src/comparison.js";
import { forecastErrors } from "../src/benchmark.js";

const hour = 3600000;

test("traffic comparisons exclude incomplete time buckets and skip gaps", () => {
  const points = Array.from({ length: 49 }, (_, index) => ({
    time: index * hour,
    views: index < 24 ? 1 : index === 48 ? 500 : 2,
  }));
  assert.deepEqual(comparePeriods(points, "hour", points[47]), {
    current: 48,
    previous: 24,
    percent: 100,
    end: 47 * hour,
  });
  points.splice(13, 1);
  assert.equal(comparePeriods(points, "hour", points[46]), null);
  const days = Array.from({ length: 14 }, (_, i) => ({
    time: i * 24 * hour,
    views: i < 7 ? 0 : 5,
  }));
  assert.equal(comparePeriods(days, "day", days[13]).percent, null);
});

test("only valid Tranco rows persist, survive rate limiting and expire", async () => {
  const mf = new Miniflare({
    modules: true,
    script: "export default {fetch(){return new Response()}}",
    d1Databases: { DB: "history" },
  });
  try {
    const db = await mf.getD1Database("DB");
    const migration = await readFile(
      new URL("../drizzle/0002_tranco.sql", import.meta.url),
      "utf8",
    );
    for (const sql of migration.split("--> statement-breakpoint"))
      await db.prepare(sql).run();
    const url = new URL("https://sample-unranked-832j.org/path");
    const now = Date.parse("2026-12-12");
    let calls = 0;
    const fetcher = async () => {
      calls++;
      if (calls > 1) return new Response(null, { status: 429 });
      return Response.json({
        domain: url.hostname,
        ranks: [
          { date: "2026-12-11", rank: 771234 },
          { date: "2026-12-10", rank: 781000 },
          { date: "2026-12-11", rank: 771234 },
          { date: "2026-02-31", rank: 1 },
        ],
      });
    };
    const load = (offset) =>
      tranco(url, fetcher, { db, now: now + offset * hour });
    const first = await load(0);
    assert.equal(first.report.listing.origin, "api");
    assert.deepEqual(
      rankSeries(first.report.listing.history).map((row) => row.views),
      [781000, 771234],
    );
    assert.equal((await load(1)).report.listing.origin, "cache");
    assert.equal(calls, 1);
    assert.equal((await load(7)).report.listing.origin, "stale");
    assert.equal((await load(169)).status, "unavailable");
  } finally {
    await mf.dispose();
  }
});

test("forecast errors use aggregate volume weights", () => {
  const series = [
    { views: 90, absolute_error: { fixed: 9 } },
    { views: 10, absolute_error: { fixed: 5 } },
  ];
  assert.equal(forecastErrors(series)[0].percent, 14);
  assert.equal(forecastErrors([])[0].percent, null);
});

import { loadReports } from "../src/progressive.js";
import { resolveTraffic } from "../src/sources.js";

test("first results are visible before slow references, and split calls match the full report", async () => {
  const db = { prepare: () => ({ bind: () => ({ first: async () => null }) }) };
  const url = new URL("https://www.suda.edu.cn/");
  const fetcher = async (address) => {
    if (new URL(address).hostname === "dashboard.simpleanalytics.com")
      return Response.json({
        ok: true,
        hostname: "www.suda.edu.cn",
        histogram: [{ date: "2026-12-10", pageviews: 10 }],
      });
    return new Response(null, { status: 404 });
  };
  const resolve = (scope) =>
    resolveTraffic(db, url, "traffic.example.org", { fetcher, scope });
  const full = await resolve();
  let complete;
  const wait = new Promise((done) => {
    complete = done;
  });
  const seen = [];
  const split = await loadReports(
    async (_path, { scope }) => {
      if (scope === "references") await wait;
      return resolve(scope);
    },
    url.href,
    (data) => {
      seen.push(data.metric);
      complete();
    },
  );
  assert.deepEqual(seen, ["pageviews", "rank"]);
  assert.deepEqual(split.reports, full.reports);
  assert.deepEqual(
    split.sources.map((row) => row.source),
    full.sources.map((row) => row.source),
  );
  const interrupted = await loadReports(
    async (_path, { scope }) => {
      if (scope === "traffic") throw new Error("Offline");
      return resolve(scope);
    },
    url.href,
    () => {},
  );
  assert.equal(interrupted.metric, "rank");
  assert.equal(interrupted.sources[0].status, "unavailable");
});
