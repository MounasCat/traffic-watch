import test from "node:test";
import assert from "node:assert/strict";
import { benchmarkIndex, annualReport, annualRows } from "../src/cn-reports.js";
import { selectRecords } from "../src/cn-client.js";
import results from "../src/data/cn-metrics.json" with { type: "json" };
import held from "../src/data/cn-check.json" with { type: "json" };
import { resolveTraffic } from "../src/sources.js";

test("annual data is portal-specific and distinct from university, department and rolling traffic", () => {
  const rows = annualRows("www.suzhou.gov.cn");
  assert.equal(rows.length, 9);
  assert.deepEqual(annualRows("suzhou.gov.cn"), rows);
  for (const host of [
    "www.suda.edu.cn",
    "data.suzhou.gov.cn",
    "suzhou.gov.cn.example.com",
    "toString",
  ])
    assert.deepEqual(annualRows(host), []);
  const r = annualReport(new URL("https://www.suzhou.gov.cn/news"));
  assert.equal(r.metric, "annual-pv");
  assert.deepEqual(rows[0].slice(0, 4), [2025, 19519093, 10260520, 15646]);
  assert.equal(r.asOf, "2025-12-31");
  assert.equal(r.points.length, 0);
  assert.equal(r.periodStart, "2025-01-01");
});
test("all annual sources and held-out predictions are traceable to one site-year", () => {
  const all = benchmarkIndex();
  assert.equal(all.length, results.count);
  assert.equal(new Set(all.map((r) => r.site + "/" + r.year)).size, all.length);
  assert.equal(selectRecords(all, "2025", "suzhou.gov.cn").length, 1);
  assert.equal(selectRecords(all, "", "3205000002").length, 9);
  assert.equal(
    selectRecords(all, "2025", "苏州市人民政府门户网站")[0].pv,
    19519093,
  );
  assert.equal(held.length, results.matched);
  assert.equal(results.rankedSite.rank.n, held.length);
  for (const row of all) {
    const link = new URL(row.url);
    assert.ok(link.protocol === "https:" && link.hostname.endsWith(".gov.cn"));
    assert.ok(row.pv >= row.uv && row.uv > 0);
  }
  for (const r of held) {
    assert.ok(r.months >= 6 && r.months <= 12);
    assert.ok(
      all.some((a) => a.host === r.host && a.year === 2025 && a.pv === r.pv),
    );
  }
});
test("an offline Tranco fallback cannot supersede domestic reported PV", async () => {
  const db = { prepare: () => ({ bind: () => ({ first: async () => null }) }) };
  const r = await resolveTraffic(
    db,
    new URL("https://www.suzhou.gov.cn/"),
    "report.example.org",
    { fetcher: async () => new Response(null, { status: 404 }) },
  );
  assert.equal(r.metric, "annual-pv");
  assert.equal(r.facts[0].value, 19519093);
});
