import { test } from "node:test";
import assert from "node:assert/strict";
import additional from "../src/data/cn-additional.json" with { type: "json" };
import reviewed from "../src/data/cn-reviewed.json" with { type: "json" };
import growth from "../src/data/annual-growth.json" with { type: "json" };
import snapshot from "../src/data/domestic.json" with { type: "json" };
import { profileFor, portalEstimate, localScope } from "../src/domestic.js";
import { annualReport } from "../src/cn-reports.js";
import { resolveTraffic } from "../src/sources.js";
import { loadReports } from "../src/progressive.js";
import { selectReports } from "../src/report-order.js";
const url = (host) => new URL("https://" + host);
const lookup = (host) => profileFor(url(host), annualReport(url(host)));

test("directory is exact, with independent suffix evidence and no category borrowing", () => {
  assert.equal(lookup("www.jd.com").category, "购物电商");
  assert.equal(lookup("baidu.com").category, "搜索引擎");
  assert.equal(lookup("www.suda.edu.cn").category, "高等教育");
  assert.equal(lookup("foo.suda.edu.cn").category, "教育机构");
  for (const host of [
    "suzhou.gov.cn.evil.example",
    "edu.cn.example.org",
    "x.jd.com",
    "constructor",
    "__proto__",
  ])
    assert.equal(lookup(host), null);
  assert.equal(lookup("foo.suzhou.gov.cn").forecast, undefined);
  assert.equal(lookup("new-example.cn").category, "行业待确认");
  assert.equal(localScope(url("www.nju.edu.cn")), true);
});

test("a measured year always wins, page queries and changed identity cannot reuse site estimates", () => {
  const target = url("www.suzhou.gov.cn");
  const report = annualReport(target);
  const profile = profileFor(target, report);
  assert.equal(profile.category, "政府门户");
  assert.equal(profile.forecast.year, 2026);
  assert.equal(profile.forecast.estimate, 19519093);
  assert.equal(portalEstimate(target, profile), null);
  for (const [i, value] of [
    [0, 2026],
    [1, 100],
    [5, "1234567890"],
  ]) {
    const changed = structuredClone(report);
    changed.years[0][i] = value;
    assert.equal(profileFor(target, changed).forecast, undefined);
  }
  for (const path of ["/news", "/?id=1"]) {
    assert.equal(lookup("suzhou.gov.cn" + path).forecast, undefined);
    assert.equal(lookup("wuhan.gov.cn" + path).forecast, undefined);
  }
  assert.equal(profileFor(url("wuhan.gov.cn"), report).forecast, undefined);
  assert.equal(
    profileFor(url("wuhan.gov.cn"), null, { referencesOnly: true }).forecast,
    undefined,
  );
});

test("all emitted ranges are positive, counties omit point estimates, warm estimates require annual records", () => {
  for (const [host, item] of Object.entries(snapshot.forecasts)) {
    const p = lookup(host);
    const f = p.forecast;
    if (
      [...additional, ...reviewed].some(
        (r) => r.host.replace(/^www\./, "") === host && r.year >= item.year,
      )
    ) {
      assert.equal(f, undefined);
      assert.equal(annualReport(url(host)).metric, "annual-pv");
      continue;
    }
    assert.ok(f, host);
    assert.ok(f.lower > 0 && f.upper > f.lower && f.calibration >= 20);
    assert.equal(f.group === "county", f.estimate === undefined);
    if (f.estimate) assert.ok(f.lower <= f.estimate && f.estimate <= f.upper);
    if (item.site)
      assert.equal(profileFor(url(host), null).forecast, undefined);
    else assert.equal(portalEstimate(url(host), p).metric, "annual-estimate");
  }
});

test("parallel queries retain profile, suppress out-of-domain US proxies and prefer measured counts", async () => {
  const db = {
    prepare: () => ({
      bind: () => ({
        first: async () => null,
        all: async () => ({ results: [] }),
      }),
    }),
  };
  const fetcher = async () => new Response(null, { status: 404 });
  for (const host of [
    "www.suda.edu.cn",
    "www.suzhou.gov.cn",
    "www.wuhan.gov.cn",
    "www.ahhs.gov.cn",
  ]) {
    const target = url(host);
    const result = await loadReports(
      (_, { scope }) =>
        resolveTraffic(db, target, "example.org", { scope, fetcher }),
      target.href,
      () => {},
    );
    assert.ok(result.profile);
    assert.ok(result.reports.every((r) => !r.pvReference));
    if (host.includes("suda")) assert.ok(!result.profile.forecast);
    else if (host.includes("suzhou")) assert.equal(result.metric, "annual-pv");
    else {
      assert.equal(result.metric, "annual-estimate");
      const preferred = selectReports(result, [
        ...result.reports,
        { source: "direct", metric: "pageviews" },
      ]);
      assert.equal(preferred.metric, "pageviews");
      assert.equal(preferred.profile, result.profile);
    }
  }
});

test("field validation reports supersede every frozen prediction in public lookup", async () => {
  const { default: field } = await import("../src/data/domestic-field.json", {
    with: { type: "json" },
  });
  const { annualIndex, benchmarkIndex } = await import("../src/cn-reports.js");
  const { default: recovery } = await import("../src/data/recovery.json", {
    with: { type: "json" },
  });
  assert.equal(
    annualIndex().length,
    benchmarkIndex().length +
      field.total +
      recovery.audit.count +
      additional.length +
      reviewed.length,
  );
  assert.ok(field.rows.length >= 8);
  for (const item of field.rows) {
    const report = annualReport(url(item.host));
    assert.equal(report.facts[0].value, item.pv);
    assert.equal(report.sourceUrl, item.url);
    assert.equal(lookup(item.host).forecast, undefined);
    assert.equal(snapshot.forecasts[item.host], undefined);
  }
});

test("local growth requires the exact prior report and stops at the next disclosure", () => {
  for (const [host, item] of Object.entries(growth.forecasts)) {
    const u = url(host);
    const report = annualReport(u);
    const f = profileFor(u, report).forecast;
    if (report.years[0][0] >= item.year) {
      assert.equal(report.years[0][5], item.site);
      assert.equal(f, undefined);
      continue;
    }
    assert.equal(f.check, "growth");
    assert.equal(f.estimate, item.estimate);
    assert.equal(f.baseline, report.years[0][1]);
    assert.ok(f.references.length >= 3);
    for (const peer of f.references) {
      const observation = annualReport(url(peer.host));
      assert.equal(observation.sourceUrl, peer.source);
      assert.equal(observation.years[0][0], item.year);
      assert.equal(observation.years[1][0], item.year - 1);
    }
    for (const [index, value] of [
      [0, item.year],
      [1, 1],
      [5, "0000000000"],
    ]) {
      const changed = structuredClone(report);
      changed.years[0][index] = value;
      assert.equal(profileFor(u, changed).forecast, undefined);
    }
  }
});

test("new disclosures resolve both aliases and preserve historical years", () => {
  for (const r of [...additional, ...reviewed]) {
    const h = r.host.replace(/^www\./, "");
    for (const name of [h, "www." + h]) {
      const result = annualReport(url(name));
      const rows = result.years.filter((row) => row[0] === r.year);
      assert.equal(rows.length, 1);
      assert.equal(rows[0][1], r.pv);
      assert.equal(rows[0][4], r.url);
      assert.equal(profileFor(url(name), null).forecast, undefined);
    }
  }
});
