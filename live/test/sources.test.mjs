import { browserPublicTraffic } from "../src/browser-sources.js";
import { estimatedMonths } from "../src/public-analytics.js";
import assert from "node:assert/strict";
import { test } from "node:test";
import { findRank, registeredDomain, resolveTraffic } from "../src/sources.js";
import { trafficTarget } from "../src/traffic.js";
import { snapshot } from "../src/data/tranco.js";

const options = { now: Date.parse("2026-12-11T03:00:00Z") };
const rest = { prepare: () => ({ bind: () => ({ first: async () => null }) }) };
const missing = () => new Response(null, { status: 404 });
const host = "traffic.example.org";

test("public pageviews take precedence while the other sources remain available", async () => {
  const calls = [];
  const resolve = async (address) => {
    const endpoint = new URL(address);
    calls.push(endpoint.href);
    if (endpoint.hostname === "api.similarweb.com")
      return Response.json({ visits: [{ date: "2026-11-01", visits: 7200 }] });
    if (endpoint.pathname === "/www.simpleanalytics.com.json") return missing();
    return Response.json({
      ok: true,
      hostname: "simpleanalytics.com",
      timezone: "Europe/Amsterdam",
      histogram: [{ date: "2026-12-10", pageviews: 843 }],
    });
  };
  const data = await resolveTraffic(
    rest,
    trafficTarget("https://www.simpleanalytics.com"),
    host,
    {
      ...options,
      fetcher: resolve,
      similarwebKey: "authorized-test-key",
    },
  );
  assert.equal(data.metric, "pageviews");
  assert.equal(data.measuredHost, "simpleanalytics.com");
  assert.equal(data.summary.recent, 843);
  assert.match(data.sourceUrl, /simpleanalytics\.com\/simpleanalytics\.com/);
  assert.equal(
    calls.filter((url) =>
      url.startsWith("https://dashboard.simpleanalytics.com/"),
    ).length,
    2,
  );
  assert.deepEqual(
    data.reports.slice(0, 2).map(({ source }) => source),
    ["Simple Analytics", "Similarweb API"],
  );
});

test("licensed traffic estimates are labeled as visits and never scored as a pageview anomaly", async () => {
  const fetcher = async (address) => {
    const url = new URL(address);
    if (url.hostname === "dashboard.simpleanalytics.com") return missing();
    assert.equal(
      url.pathname,
      "/v1/website/suda.edu.cn/total-traffic-and-engagement/visits",
    );
    assert.equal(url.searchParams.get("granularity"), "monthly");
    return Response.json({ visits: [{ date: "2026-11-01", visits: 574900 }] });
  };
  const report = await resolveTraffic(
    rest,
    trafficTarget("www.suda.edu.cn"),
    host,
    {
      ...options,
      similarwebKey: "fixture-only",
      fetcher,
    },
  );
  assert.equal(report.source, "Similarweb API");
  assert.equal(report.metric, "estimated-visits");
  assert.equal(report.bucket, "month");
  assert.equal(report.summary.recent, 574900);
  assert.equal(report.summary.anomaly, null);
  assert.deepEqual(estimatedMonths({ visits: [] }), []);
});

test("Tranco rank uses the correct public suffix and does not carry traffic or estimates", async () => {
  assert.equal(registeredDomain("www.suda.edu.cn"), "suda.edu.cn");
  assert.equal(registeredDomain("xyz.github.io"), "xyz.github.io");
  const rank = findRank("google.com");
  assert.ok(rank >= 1 && rank <= snapshot.coverage);
  const data = await resolveTraffic(
    rest,
    trafficTarget("www.google.com"),
    host,
    { ...options, fetcher: missing },
  );
  assert.equal(data.metric, "rank");
  assert.equal(data.source, "Tranco");
  assert.equal(data.measuredHost, "google.com");
  assert.equal(data.listing.rank, rank);
  assert.equal(
    data.sourceUrl,
    `https://tranco-list.eu/list/${snapshot.listId}`,
  );
  assert.deepEqual(data.points, []);
  assert.equal(data.summary, undefined);
});

test("temporary failures are retryable and setup is reserved for exhausted sources", async () => {
  const target = trafficTarget("source-test-no-existing-data-981724.net");
  const retry = await resolveTraffic(rest, target, host, {
    ...options,
    fetcher: async () => new Response(null, { status: 503 }),
  });
  assert.equal(retry.status, "retry");
  const absent = await resolveTraffic(rest, target, host, {
    ...options,
    fetcher: missing,
  });
  assert.equal(absent.status, "unconnected");
  assert.equal(absent.sources.at(-1).status, "out-of-coverage");
});

test("public dashboard uses the official alternate endpoint if the main endpoint is offline", async () => {
  const fetcher = async (address) => {
    const url = new URL(address);
    if (url.hostname === "dashboard.simpleanalytics.com")
      return new Response(null, { status: 503 });
    assert.equal(url.hostname, "simpleanalytics.com");
    return Response.json({
      ok: true,
      hostname: "simpleanalytics.com",
      histogram: [{ date: "2026-12-10", pageviews: 843 }],
    });
  };
  const data = await resolveTraffic(
    rest,
    trafficTarget("simpleanalytics.com"),
    host,
    {
      ...options,
      fetcher,
    },
  );
  assert.equal(data.source, "Simple Analytics");
  assert.equal(data.summary.recent, 843);
});

test("visitors query Simple Analytics directly when the hosted server cannot reach it", async () => {
  const sources = [
    { source: "站点授权统计", status: "unconnected" },
    { source: "Simple Analytics", status: "unavailable" },
    { source: "Tranco", status: "out-of-coverage" },
  ];
  const pending = {
    status: "retry",
    url: "https://simpleanalytics.com/",
    sources,
  };
  const browser = await browserPublicTraffic(pending, async () =>
    Response.json({
      ok: true,
      hostname: "simpleanalytics.com",
      histogram: [{ date: "2026-12-10", pageviews: 843 }],
    }),
  );
  assert.equal(browser.source, "Simple Analytics");
  assert.equal(browser.summary.recent, 843);
  assert.equal(
    (await browserPublicTraffic(pending, missing)).status,
    "unconnected",
  );
});
