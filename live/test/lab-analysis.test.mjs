import assert from "node:assert/strict";
import test from "node:test";
import { csvText } from "../src/export.js";
import { parseAudit, analyze, auditCSV } from "../src/lab/analysis.js";
import { lookupHosts } from "../src/lab/lookup.js";
import { pageviewSnapshot } from "../src/server/estimates.js";

const header = "host,start,end,pv\n";
const period = {
  kind: "calendar-month",
  start: "2026-11-01",
  end: "2026-11-30",
};
const row = (host, actual) => ({
  host,
  start: period.start,
  end: period.end,
  actual,
});
const scenario = (host, value, flags = [], attrs = {}) => ({
  url: "https://" + host + "/",
  domain: host,
  status: "estimated",
  metric: "pageviews",
  observation: null,
  reason: null,
  estimates: [
    {
      value,
      low: 10,
      high: 10000,
      model: "sitemap",
      basis: "small-sites",
      flags,
      period,
      sourceUrl: null,
      ...attrs,
    },
  ],
});

test("CSV input handles BOM, quoted thousands, case and exact hostname aliases", () => {
  assert.deepEqual(
    parseAudit(
      '\ufeff"Host",START,end,PV\r\n"https://B.Example.org/",2026-11-01,2026-11-30,"1,244"\r\n',
    ),
    [row("b.example.org", 1244)],
  );
  assert.deepEqual(parseAudit("host\nwww.example.org\n\nExample.ORG.\n"), [
    { host: "www.example.org" },
    { host: "example.org" },
  ]);
  assert.equal(parseAudit("例子.中国")[0].host, "xn--fsqu00a.xn--fiqs8s");
  assert.equal(parseAudit("sample.org,2024-02-01,2024-02-29,0")[0].actual, 0);
});

test("malformed or sensitive CSV rows stop the whole submission and report only a line number", () => {
  for (const [input, code, line] of [
    [" ", "empty"],
    [header, "empty"],
    ['"host,start,end,pv"\na.org', "host", 1],
    ["a.org\nA.ORG.", "duplicate", 2],
    [header + "a.org", "format", 2],
    [header + 'a.org,2024-02-01,2024-02-29,"22', "format", 2],
    [header + "a.org,2024-02-01,2024-02-29,2,000", "format", 2],
    [header + "a.org,2024-02-01,2024-02-29,=1+2", "pv", 2],
    [header + "a.org,2024-02-01,2024-02-29,", "pv", 2],
    [header + "a.org,2024-02-01,2024-02-29,9007199254740992", "pv", 2],
    [header + "a.org,2023-02-01,2023-02-29,4", "dates", 2],
    [header + "a.org,2023-02-01,2022-02-28,4", "dates", 2],
    ["a.org\nb.org/path", "host", 2],
    ["http://user:private@a.org", "host", 1],
    ["a.org?secret=123", "host", 1],
    ["a.org#fragment", "host", 1],
    ["127.0.0.1", "host", 1],
    ["a.local", "host", 1],
    ["中".repeat(22000), "size"],
    [Array.from({ length: 21 }, (_, i) => i + ".org").join("\n"), "limit", 21],
  ]) {
    assert.throws(
      () => parseAudit(input),
      (err) => err.code === code && err.message === code && err.line === line,
    );
  }
});

test("reported values, missing coverage, mismatched periods and broader scopes cannot improve hit rate", () => {
  const rows = [
    "vinci.sdut.edu.cn",
    "example.org",
    "a.org",
    "b.org",
    "c.org",
    "d.org",
    "e.org",
    "f.org",
    "www.g.org",
    "h.org",
    "i.org",
  ].map((host, i) => row(host, i === 6 ? 0 : 100));
  const sn = (host) => pageviewSnapshot(new URL("https://" + host));
  const report = analyze(rows, [
    sn(rows[0].host),
    sn(rows[1].host),
    scenario("a.org", 180),
    scenario("b.org", 125),
    scenario("c.org", null, ["interval-only"]),
    scenario("d.org", 555, ["wide-interval"]),
    scenario("e.org", 100),
    scenario("f.org", 100, ["includes-subdomains"]),
    { ...scenario("www.g.org", 100), domain: "g.org" },
    scenario("h.org", 100, [], {
      period: { kind: "rolling-30d", start: "2026-11-11", end: "2026-12-10" },
    }),
    scenario("i.org", 100, [], { model: "compact" }),
  ]);
  assert.deepEqual(report.counts, {
    sites: 11,
    measured: 1,
    estimated: 9,
    unavailable: 1,
  });
  assert.deepEqual(
    report.records.map((r) => r.result),
    [
      "measured",
      "unavailable",
      "scored",
      "scored",
      "range",
      "range",
      "zero",
      "scope",
      "scope",
      "period",
      "scored",
    ],
  );
  assert.equal(report.records[2].hit, false);
  assert.equal(report.records[5].value, null);
  assert.deepEqual(report.groups[0], {
    model: "sitemap",
    basis: "small-sites",
    period,
    points: 2,
    matched: 5,
    hits: 1,
    covered: 4,
    median: 1.525,
    p90: 1.8,
  });
  assert.equal(report.groups.length, 2);
  assert.equal(report.groups[1].hits, 1);
  assert.ok(!csvText(auditCSV(report.records)).includes("555"));
});

test("identical dates still require independent cadence and model cohorts", () => {
  const item = scenario("a.org", 100);
  item.estimates.push({
    ...item.estimates[0],
    period: { ...period, kind: "rolling-30d" },
    value: 190,
  });
  const report = analyze([row("a.org", 100)], [item]);
  assert.equal(report.counts.sites, 1);
  assert.deepEqual(
    report.groups.map((g) => [g.hits, g.period.kind]),
    [
      [1, "calendar-month"],
      [0, "rolling-30d"],
    ],
  );
  const input = parseAudit(
    "www.nasa.gov\nwww.nih.gov\nblog.diqigan.cn\nexample.org",
  );
  const snapshots = input.map((r) =>
    pageviewSnapshot(new URL("https://" + r.host)),
  );
  const noTruth = analyze(input, snapshots);
  assert.deepEqual(noTruth.groups, []);
  assert.equal(noTruth.comparisons.length, 1);
  assert.deepEqual(
    noTruth.comparisons[0].entries.map((r) => r.scope),
    ["www.nasa.gov", "www.nih.gov"],
  );
});

test("wrong or ambiguous snapshot responses are rejected before export", () => {
  const item = scenario("a.org", 123);
  const e = item.estimates[0];
  for (const items of [
    null,
    [],
    [null],
    [{ ...item, status: "measured" }],
    [{ ...item, status: "unavailable" }],
    [{ ...item, url: "https://b.org/" }],
    [{ ...item, metric: "visits" }],
    [{ ...item, estimates: [e, e] }],
    ...[
      { value: 0 },
      { value: 1.5 },
      { low: 234 },
      { high: 12 },
      { flags: ["other"] },
      { period: { ...period, end: "2026-11-29" } },
      { period: { ...period, kind: "rolling-30d", end: "2026-12-01" } },
    ].map((change) => [{ ...item, estimates: [{ ...e, ...change }] }]),
  ]) {
    assert.throws(() => analyze([row("a.org", 100)], items), {
      code: "response",
    });
  }
});

test("HTTP transport sends only normalized hostnames and rejects oversized or rate-limited batches", async () => {
  const signal = new AbortController().signal;
  const out = await lookupHosts(
    ["https://A.org/", "b.org"],
    signal,
    async (url, init) => {
      assert.equal(url, "/api/v1/estimates/batch");
      assert.equal(init.body, '{"urls":["a.org","b.org"]}');
      assert.equal(init.signal, signal);
      assert.equal(init.credentials, "omit");
      assert.equal(init.referrerPolicy, "no-referrer");
      assert.equal(init.redirect, "error");
      assert.equal(init.method, "POST");
      return Response.json({ apiVersion: "v1", data: { items: [] } });
    },
  );
  assert.deepEqual(out, []);
  const long = ("x".repeat(60) + ".").repeat(4) + "org";
  await assert.rejects(lookupHosts(Array(20).fill(long), signal, assert.fail), {
    code: "batchSize",
  });
  await assert.rejects(lookupHosts(["a.org?test=secret"], signal, assert.fail));
  for (const [code, res] of [
    ["response", Response.json({ apiVersion: "v2", data: { items: [] } })],
    ["limitTime", new Response("private", { status: 429 })],
    ["network", new Response("private", { status: 502 })],
  ])
    await assert.rejects(
      lookupHosts(["a.org"], signal, async () => res),
      { code },
    );
});

test("a changed URL cannot relabel another measurement, even when the response repeats our URL", () => {
  const rows = parseAudit("a.org\nb.org");
  const copied = ["www.nasa.gov", "www.nih.gov"].map((host, i) => ({
    ...pageviewSnapshot(new URL("https://" + host)),
    url: "https://" + rows[i].host + "/",
  }));
  assert.throws(() => analyze(rows, copied), { code: "response" });
  assert.throws(
    () =>
      analyze(
        rows,
        copied.map((r, i) => ({ ...r, domain: rows[i].host })),
      ),
    { code: "response" },
  );
  assert.throws(
    () =>
      analyze(rows, [
        scenario("a.org", 100),
        { ...scenario("b.org", 30), domain: "a.org" },
      ]),
    { code: "response" },
  );
  const valid = pageviewSnapshot(new URL("https://pengs.top"));
  assert.equal(
    analyze([{ host: "pengs.top" }], [valid]).records[0].result,
    "measured",
  );
  const publisher = pageviewSnapshot(new URL("https://www.lemonde.fr"));
  assert.equal(publisher.observation.source, "ACPM");
  assert.equal(
    analyze([{ host: "www.lemonde.fr" }], [publisher]).records[0].result,
    "measured",
  );
});
